"""Camera or folder → Localizer → web UI and saved snapshots.

Run python -m vpr.demo --help from the repository root. The same template
renders saved predictions in demo.html without starting a Python server.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np

RADIUS = 5.0                       # metros, el mismo criterio de positivo que el Recall@N
WEAK_INLIERS = 15                  # aviso visual, independiente del umbral para reordenar
N_SHOW = 5                         # candidatos por fila en la página
IMG_EXT = (".png", ".jpg", ".jpeg")
CSV_COLS = ["id", "hora", "consulta", "mejor", "x", "y", "similitud", "inliers", "puesto_antes", "ms_total",
            "x_real", "y_real", "error_m", "correcto"]
LINE_BGR = (0, 215, 255)           # amarillo: se ve sobre pasto, cielo y pavimento


def decode_rgb(data: bytes) -> np.ndarray:
    bgr = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError("la imagen recibida no se pudo leer")
    return np.ascontiguousarray(bgr[:, :, ::-1])


def short(path: Path) -> str:
    """La ruta con ~ en vez de la carpeta personal, para el encabezado de la página."""
    try:
        return "~/" + str(Path(path).resolve().relative_to(Path.home().resolve()))
    except ValueError:
        return str(path)


def jpeg(bgr: np.ndarray, width: int | None = None, quality: int = 85) -> bytes:
    """JPEG para la página, achicado a `width` de ancho si es más grande."""
    if width and bgr.shape[1] > width:
        bgr = cv2.resize(bgr, (width, round(bgr.shape[0] * width / bgr.shape[1])), interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, quality])[1].tobytes()


# --------------------------------------------------------------------------
# Fuentes de imágenes
# --------------------------------------------------------------------------
class JetsonSource:
    """Pide un cuadro nuevo a grabar_zed.py --servir en cada captura."""

    live_ms = 120                                  # pausa de la página entre dos cuadros de la vista en vivo

    def __init__(self, url: str, timeout: float = 20.0):
        self.url = url.rstrip("/")
        self.timeout = timeout
        self.n = 0
        # La página carga la vista directo desde la Jetson. /vista existe desde la versión
        # del 16-dic de grabar_zed.py; con una anterior la página pasa sola a /vista.png.
        self.live = [f"{self.url}/vista", f"{self.url}/vista.png"]

    def describe(self) -> str:
        return f"cámara del Panther ({self.url})"

    def next(self) -> tuple[np.ndarray, dict]:
        try:
            with urllib.request.urlopen(f"{self.url}/captura.png", timeout=self.timeout) as r:
                data = r.read()
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"la Jetson respondió {e.code} ({e.reason})") from e
        except OSError as e:                       # sin red, puerto cerrado o demasiado lento
            raise RuntimeError(f"no se pudo pedir la imagen a {self.url} ({e}). ¿Corre grabar_zed.py --servir "
                               "en la misma red?") from e
        self.n += 1
        return decode_rgb(data), {"nombre": f"captura {self.n}", "real": None}


class RouteSource:
    """Imágenes de un recorrido ya grabado, al azar (un punto cualquiera de la ruta) o en orden.

    `folder` es la carpeta que deja armar_ruta.py (query/ y query_poses.csv ya
    alineadas al recorrido 1) o una carpeta con imágenes sueltas, sin posición.
    La "cámara en vivo" de la página muestra la imagen que se va a capturar.
    """

    live_ms = 800

    def __init__(self, folder: str | Path, order: str = "azar", seed: int = 0):
        folder = Path(folder).expanduser()
        self.dir = folder / "query" if (folder / "query").is_dir() else folder
        if not self.dir.is_dir():
            raise FileNotFoundError(f"no existe la carpeta {self.dir}")
        self.names = sorted(p.name for p in self.dir.iterdir() if p.suffix.lower() in IMG_EXT)
        if not self.names:
            raise FileNotFoundError(f"no hay imágenes en {self.dir}")
        self.real: dict[str, tuple[float, float]] = {}
        poses = folder / "query_poses.csv"
        if poses.exists():
            with open(poses) as f:
                self.real = {r["filename"]: (float(r["x"]), float(r["y"])) for r in csv.DictReader(f)}
        self.aligned = (folder / "alineacion.json").exists()
        n = len(self.names)
        self.order = np.random.default_rng(seed).permutation(n) if order == "azar" else np.arange(n)
        self.i = 0
        self.live = ["/vivo.jpg"]
        self._preview: tuple[str, bytes] = ("", b"")

    def describe(self) -> str:
        pos = "con posición real" if self.real else "sin posición real"
        return f"recorrido grabado {short(self.dir)} ({len(self.names)} imágenes, {pos})"

    def _name(self) -> str:
        return self.names[self.order[self.i % len(self.names)]]

    def _read(self, name: str) -> np.ndarray:
        bgr = cv2.imread(str(self.dir / name), cv2.IMREAD_COLOR)
        if bgr is None:
            raise FileNotFoundError(self.dir / name)
        return bgr

    def preview(self) -> bytes:
        """JPEG de la imagen que tomará la próxima captura."""
        name = self._name()
        if self._preview[0] != name:
            self._preview = (name, jpeg(self._read(name), 1280))
        return self._preview[1]

    def next(self) -> tuple[np.ndarray, dict]:
        name = self._name()
        self.i += 1
        bgr = self._read(name)
        return np.ascontiguousarray(bgr[:, :, ::-1]), {"nombre": name, "real": self.real.get(name)}


# --------------------------------------------------------------------------
# Capturas
# --------------------------------------------------------------------------
class Demo:
    """Toma una imagen de la fuente, la ubica en el mapa y guarda el resultado. Una captura a la vez."""

    def __init__(self, loc, source, out_dir: str | Path, radius: float = RADIUS, n_show: int = N_SHOW, log=print):
        self.loc, self.source, self.radius, self.n_show, self.log = loc, source, radius, n_show, log
        self.out = Path(out_dir).expanduser()
        self.out.mkdir(parents=True, exist_ok=True)
        self.results: list[dict] = []
        self.images: dict[int, dict[str, bytes]] = {}
        self.db_jpg: dict[int, bytes] = {}
        self.busy = threading.Lock()
        self.error: str | None = None
        self.pending: dict | None = None           # la captura en curso, para mostrarla mientras se procesa
        self.expected_s: float | None = None       # lo que tardó el calentamiento, para la barra de avance
        self.csv = self.out / "capturas.csv"
        if not self.csv.exists():
            self.csv.write_text(",".join(CSV_COLS) + "\n")

    def warm_up(self) -> float:
        """Ubica la primera imagen del mapa para cargar todo antes de la demo. Devuelve los segundos."""
        rgb = cv2.imread(str(self.loc.db_path(0)), cv2.IMREAD_COLOR)[:, :, ::-1]
        self.loc.localize(np.ascontiguousarray(rgb))
        t0 = time.perf_counter()
        self.loc.localize(np.ascontiguousarray(rgb))
        self.expected_s = time.perf_counter() - t0
        return self.expected_s

    def capture(self) -> dict:
        """Captura y espera el resultado."""
        with self.busy:
            try:
                return self._capture()
            finally:
                self.pending = None

    def start(self) -> bool:
        """Captura en otro hilo, para que la página siga respondiendo. False si ya hay una en curso."""
        if not self.busy.acquire(blocking=False):
            return False

        def run():
            try:
                self.error = None
                self._capture()
            except Exception as e:                 # se muestra en la página y en la terminal
                self.error = str(e)
                self.log(f"ERROR: {e}")
            finally:
                self.pending = None
                self.busy.release()

        threading.Thread(target=run, daemon=True).start()
        return True

    def _capture(self) -> dict:
        k = len(self.results) + 1
        t0 = time.perf_counter()
        self.pending = {"id": k, "t0": t0, "jpg": None}
        rgb, meta = self.source.next()
        bgr = np.ascontiguousarray(rgb[:, :, ::-1])
        self.pending["jpg"] = jpeg(bgr, 1280)
        ms_img = 1000 * (time.perf_counter() - t0)
        r = self.loc.localize(rgb, query_id=k)
        cands = [dict(c) for c in r.candidates]
        res = {"id": k, "hora": datetime.now().strftime("%H:%M:%S"), "consulta": meta["nombre"],
               "metodo": r.method, "verificacion": r.verifier, "mejor": cands[0], "candidatos": cands,
               "ms": {**r.ms, "imagen": round(ms_img, 1)}, "real": None}
        # Normalized coordinates allow the same overlay on mobile and desktop.
        res["pairs"] = []
        if r.best_matches_xy is not None and len(r.best_matches_xy[0]):
            left, right = r.best_matches_xy
            db = self.loc.map["local"][self.loc.local_kind][r.best["db_index"]]
            size = (*self.loc.resize.target_size(rgb.shape[1], rgb.shape[0]), *db["hw"][::-1])
            points = np.column_stack((left, right)) / np.asarray(size)
            take = np.linspace(0, len(points)-1, min(32, len(points)), dtype=int)
            res["pairs"] = points[take].round(5).tolist()
        ok = None
        if meta.get("real") is not None:
            xr, yr = meta["real"]
            dist = [math.hypot(c["x"] - xr, c["y"] - yr) for c in cands]
            ok = [d <= self.radius for d in dist]
            for c, d, g in zip(cands, dist, ok):
                c.update(error_m=round(d, 2), correcto=g)
            res.update(real=[xr, yr], error_m=round(dist[0], 2), correcto=ok[0],
                       primer_correcto=next((i + 1 for i, g in enumerate(ok) if g), None))
        best = cands[0]
        clean, lines = self.pair_images(bgr, r)
        dbg = self.loc.debug_image(rgb, r, n_show=self.n_show, ok=ok)
        cv2.imwrite(str(self.out / f"{k:03d}_consulta.png"), bgr)
        cv2.imwrite(str(self.out / f"{k:03d}_candidatos.jpg"), dbg, [cv2.IMWRITE_JPEG_QUALITY, 90])
        cv2.imwrite(str(self.out / f"{k:03d}_calces.jpg"), lines, [cv2.IMWRITE_JPEG_QUALITY, 90])
        self.images[k] = {"consulta": jpeg(bgr, 1280), "par": jpeg(clean, 1600), "calces": jpeg(lines, 1600)}
        with open(self.csv, "a", newline="") as f:
            real = res["real"] or ["", ""]
            csv.writer(f).writerow([k, res["hora"], meta["nombre"], best["image"], best["x"], best["y"],
                                    best["similarity"], best["inliers"], best["rank_before"], r.ms["total"],
                                    *real, res.get("error_m", ""), res.get("correcto", "")])
        self.results.append(res)
        msg = (f"captura {k} ({meta['nombre']}): imagen {best['image']} del mapa en ({best['x']:.1f}, "
               f"{best['y']:.1f}) m, {best['inliers']} inliers, puesto {best['rank_before']} antes del "
               f"re-ranking, {r.ms['total'] / 1000:.1f} s")
        if "error_m" in res:
            msg += f", a {res['error_m']:.1f} m del lugar real ({'bien' if res['correcto'] else 'MAL'})"
        self.log(msg)
        return res

    def pair_images(self, q_bgr: np.ndarray, r, h: int = 400, gap: int = 8) -> tuple[np.ndarray, np.ndarray]:
        """La consulta y el lugar elegido lado a lado, en color: sin líneas y con las de los calces inliers.

        Los puntos de los calces están en el tamaño con que se verificó
        (Resize del mapa), así que cada imagen se escala desde ese tamaño.
        """
        db_bgr = cv2.imread(str(self.loc.db_path(r.best["db_index"])), cv2.IMREAD_COLOR)
        if db_bgr is None:
            db_bgr = np.full_like(q_bgr, 60)
        tiles, scales = [], []
        for img in (q_bgr, db_bgr):
            tw, th = self.loc.resize.target_size(img.shape[1], img.shape[0])   # tamaño de la verificación
            w = round(tw * h / th)
            tiles.append(cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA))
            scales.append((w / tw, h / th))
        sep = np.full((h, gap, 3), 255, np.uint8)
        clean = np.hstack([tiles[0], sep, tiles[1]])
        lines = clean.copy()
        if r.best_matches_xy is not None:
            xy_q, xy_db = r.best_matches_xy
            (sxq, syq), (sxd, syd) = scales
            off = tiles[0].shape[1] + gap
            step = max(1, len(xy_q) // 150)
            for (x1, y1), (x2, y2) in zip(xy_q[::step], xy_db[::step]):
                p1 = (round(x1 * sxq), round(y1 * syq))
                p2 = (round(x2 * sxd) + off, round(y2 * syd))
                cv2.line(lines, p1, p2, LINE_BGR, 1, cv2.LINE_AA)
                cv2.circle(lines, p1, 3, LINE_BGR, -1, cv2.LINE_AA)
                cv2.circle(lines, p2, 3, LINE_BGR, -1, cv2.LINE_AA)
        return clean, lines

    def db_image(self, i: int) -> bytes:
        if i not in self.db_jpg:
            bgr = cv2.imread(str(self.loc.db_path(i)), cv2.IMREAD_COLOR)
            if bgr is None:
                raise FileNotFoundError(self.loc.db_path(i))
            self.db_jpg[i] = jpeg(bgr, 640)
        return self.db_jpg[i]

    def state(self) -> dict:
        p = self.pending
        return {"ultimo": len(self.results), "ocupado": self.busy.locked(), "error": self.error,
                "pendiente": p["id"] if p else None, "con_imagen": bool(p and p["jpg"]),
                "transcurrido": round(time.perf_counter() - p["t0"], 1) if p else 0.0,
                "resumen": self.summary()}

    def summary(self) -> dict:
        """Aciertos de las capturas con posición real (solo en el ensayo con un recorrido grabado)."""
        known = [r for r in self.results if r["real"] is not None]
        return {"capturas": len(self.results), "con_posicion": len(known),
                "correctas": sum(r["correcto"] for r in known)}


# --------------------------------------------------------------------------
# Página
# --------------------------------------------------------------------------
PAGE = (Path(__file__).resolve().parents[1] / "demo.html").read_text(encoding="utf-8")
REPLAY_SCRIPT = '<script src="examples/campus/replay.js"></script>'


def ui_settings(demo):
    loc = demo.loc
    return {"metodo": "AnyLoc" if loc.method == "anyloc" else loc.method,
            "verificacion": loc.verifier, "radio": demo.radius,
            "debil": WEAK_INLIERS, "n_show": demo.n_show,
            "n_mapa": len(loc.db_names), "modelo": loc.cfg.model if loc.method in ("anyloc", "cls") else "RootSIFT"}


def make_server(demo: Demo, port: int = 8800, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    loc, src = demo.loc, demo.source
    settings = dict(ui_settings(demo), vivo=src.live, vivo_ms=src.live_ms,
                    camera=isinstance(src, JetsonSource), expected=demo.expected_s)
    config = json.dumps(settings).replace("<", "\\u003c")
    page = PAGE.replace(REPLAY_SCRIPT, f"<script>window.runtime = {config}</script>").encode()
    mapa = json.dumps({"xy": np.asarray(loc.db_xy).tolist(), "nombres": list(loc.db_names)}).encode()

    class Handler(BaseHTTPRequestHandler):
        def send(self, body: bytes, kind: str, code: int = 200):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, obj, code: int = 200):
            self.send(json.dumps(obj).encode(), "application/json", code)

        def do_GET(self):
            path = self.path.split("?")[0]
            try:
                if path == "/":
                    return self.send(page, "text/html; charset=utf-8")
                if path == "/mapa.json":
                    return self.send(mapa, "application/json")
                if path == "/estado.json":
                    return self.send_json(demo.state())
                if path == "/pendiente.jpg":
                    p = demo.pending
                    if p and p["jpg"]:
                        return self.send(p["jpg"], "image/jpeg")
                    return self.send_json({"error": "no hay captura en curso"}, 404)
                if path == "/vivo.jpg" and hasattr(src, "preview"):
                    return self.send(src.preview(), "image/jpeg")
                m = re.fullmatch(r"/captura/(\d+)\.json", path)
                if m and 1 <= int(m[1]) <= len(demo.results):
                    return self.send_json(demo.results[int(m[1]) - 1])
                m = re.fullmatch(r"/captura/(\d+)_(consulta|par|calces)\.jpg", path)
                if m and int(m[1]) in demo.images:
                    return self.send(demo.images[int(m[1])][m[2]], "image/jpeg")
                m = re.fullmatch(r"/db/(\d+)\.jpg", path)
                if m and int(m[1]) < len(loc.db_names):
                    return self.send(demo.db_image(int(m[1])), "image/jpeg")
                self.send_json({"error": "no existe"}, 404)
            except Exception as e:
                self.send_json({"error": str(e)}, 500)

        def do_POST(self):
            if self.path.split("?")[0] == "/capturar":
                return self.send_json({"empezo": demo.start()})
            self.send_json({"error": "no existe"}, 404)

        def log_message(self, *_):
            pass

    return ThreadingHTTPServer((host, port), Handler)


def read_terminal(demo: Demo):
    """Enter en la terminal también captura."""
    for _ in sys.stdin:
        if not demo.start():
            print("todavía va la captura anterior", flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Demo de localización: captura una imagen y la ubica en el mapa")
    ap.add_argument("--map", required=True, help="mapa de vpr.localizer build (.pt)")
    ap.add_argument("--route", help="carpeta del recorrido 1 con db/ (por defecto la guardada en el mapa)")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--jetson", metavar="URL", help="grabar_zed.py --servir, p. ej. http://<IP_JETSON>:8765")
    src.add_argument("--consultas", metavar="CARPETA", help="recorrido grabado para ensayar (salida de armar_ruta.py)")
    ap.add_argument("--orden", choices=("azar", "secuencial"), default="azar", help="con --consultas")
    ap.add_argument("--method", default="anyloc")
    ap.add_argument("--verifier", default="xfeat-fundamental")
    ap.add_argument("--top-n", type=int, default=10)
    ap.add_argument("--min-inliers", type=int, default=0, help="umbral del re-ranking (ver rerank.reorder)")
    ap.add_argument("--device", default="cuda", help="cuda si hay GPU; si no, la CPU")
    ap.add_argument("--port", type=int, default=8800)
    ap.add_argument("--host", default="127.0.0.1",
                    help="0.0.0.0 para abrir la página desde otro computador de la red")
    ap.add_argument("--out", help="dónde guardar las capturas (por defecto demo_capturas/<fecha>)")
    ap.add_argument("--sin-navegador", action="store_true", help="no abrir el navegador")
    a = ap.parse_args(argv)

    from .localizer import Localizer
    print("cargando el mapa y DINOv2 (la primera vez tarda) ...", flush=True)
    loc = Localizer(a.map, a.method, a.verifier, a.top_n, a.device, route_dir=a.route,
                    rerank_min_inliers=a.min_inliers)
    if not loc.db_path(0).exists():
        raise SystemExit(f"no encuentro las imágenes del mapa en {loc.route / 'db'}; "
                         "pasar --route con la carpeta del recorrido 1 (la que tiene db/)")
    source = JetsonSource(a.jetson) if a.jetson else RouteSource(a.consultas, a.orden)
    if a.consultas and source.real and not source.aligned:
        print("AVISO: la carpeta no trae alineacion.json; si las posiciones no están en el marco del recorrido 1 "
              "(armar_ruta.py), la distancia al lugar real no sirve", flush=True)
    out = a.out or f"demo_capturas/{datetime.now():%Y%m%d_%H%M%S}"
    demo = Demo(loc, source, out)
    secs = demo.warm_up()
    print(f"listo: una consulta tarda {secs:.1f} s en {loc.device} "
          f"({loc.method} + {loc.verifier}, imágenes a {loc.cfg.resize})", flush=True)
    server = make_server(demo, a.port, a.host)
    url = f"http://localhost:{server.server_address[1]}"
    otro = (f"\ndesde otro computador: http://<ip de este computador>:{server.server_address[1]}"
            if a.host == "0.0.0.0" else "")
    print(f"fuente: {source.describe()}\npágina: {url}{otro}\ncapturas en: {demo.out}\n"
          "Enter aquí también captura. Ctrl+C termina.", flush=True)
    if sys.stdin and sys.stdin.isatty():
        threading.Thread(target=read_terminal, args=(demo,), daemon=True).start()
    if not a.sin_navegador:
        import webbrowser
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        s = demo.summary()
        extra = f", {s['correctas']} de {s['con_posicion']} a menos de {RADIUS:.0f} m" if s["con_posicion"] else ""
        print(f"\n{s['capturas']} capturas guardadas en {demo.out}{extra}", flush=True)


if __name__ == "__main__":
    main()
