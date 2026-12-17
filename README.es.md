# AnyLoc · Reconocimiento visual de lugares para robots móviles

[English](README.md) · [Experimentos](docs/experiments.md) · [Resultados](docs/results.md) · [Rutas propias](docs/usage.md) · [ROS 2](ros2/README.md)

¿Puede un robot reconocer el lugar donde está a partir de una sola foto tomada otro día? Este proyecto busca la imagen más parecida en un mapa, verifica sus correspondencias geométricas y devuelve la posición de la referencia elegida.

Reimplementé el método de [AnyLoc](https://arxiv.org/abs/2308.00688) desde cero sobre DINOv2 preentrenado. Añadí verificación geométrica, una interfaz web y nodos de ROS 2. Evalué la solución con conjuntos públicos y recorridos de un Husarion Panther equipado con una ZED X.

![Consultas desde el Panther con candidatos, posición y correspondencias geométricas](docs/media/walkthrough.gif)

En la consulta **044**, el primer candidato está a 31,1 m del lugar de referencia. El cuarto tiene 121 correspondencias que concuerdan con la geometría entre ambas vistas. Al subir al primer puesto, el error baja a **3,7 m**. La consulta **160** muestra cómo puede fallar el mismo criterio.

## Probarlo en tu computador

```bash
git clone https://github.com/eldiddy/anyloc.git
cd anyloc
```

**Para explorar sin instalar nada**, abre [demo.html](demo.html) desde el directorio clonado. Puedes recorrer cuatro consultas, activar las líneas de correspondencia y comparar los rankings. Esta vista reproduce cálculos guardados y funciona sin internet.

**Para ejecutar el modelo**, usa Linux, Git, Bash y Python 3.12 con `venv`. El instalador prepara un entorno local, instala PyTorch para CPU y obtiene las versiones de DINOv2 y XFeat que usa el proyecto. La primera construcción del mapa requiere internet para descargar los pesos de ViT-S/14.

```bash
bash scripts/setup_env.sh
source .venv/bin/activate
python -m vpr.localizer build --route examples/campus --config configs/demo.yaml --out maps/demo.pt
python -m vpr.demo --map maps/demo.pt --consultas examples/campus --orden secuencial --device cpu
```

Abre [localhost:8800](http://localhost:8800), selecciona **Localize frame** o presiona la barra espaciadora. **Hide matches** oculta las líneas y **Next frame** vuelve a la vista previa. Los resultados quedan en `demo_capturas/`. Para salir, presiona Ctrl+C. Carga únicamente mapas y cachés de confianza.

| [Vista previa](docs/media/preview.jpg) | [Resultado de la inferencia](docs/media/inference.jpg) |
|---|---|
| ![Consulta grabada](docs/media/preview.jpg) | ![Vista de los calces y candidatos](docs/media/inference.jpg) |

## Qué muestran los experimentos

El Recall@1 mide el porcentaje de consultas en que el primer candidato es correcto. Estos resultados corresponden a los experimentos completos. La demostración pequeña utiliza 12 referencias y un modelo más liviano.

| Escenario | Descriptor | Inicial | Con XFeat |
|---|---|---:|---:|
| Baidu Mall, 2.292 consultas | AnyLoc, 128 centros | 76,66 % | **80,80 %** |
| Gardens Point, 200 consultas | DINOv2 CLS | 72,00 % | **94,50 %** |
| Gardens Point, 200 consultas | AnyLoc, 128 centros | **98,00 %** | 95,00 % |
| Campus con el Panther, 241 consultas | VLAD–RootSIFT | 43,57 % | **69,29 %** |

La verificación geométrica puede corregir el ranking cuando ya hay una referencia válida entre las diez primeras. También puede desplazar un acierto por falta de correspondencias fiables o por patrones repetidos. La posición devuelta es la de una foto del mapa. La precisión depende de su separación y del alineamiento de los recorridos.

## Recorrido por el código

1. [Extracción](vpr/backbone.py) de facetas de DINOv2 en una o varias capas.
2. [K-means esférico](vpr/kmeans.py) por bloques con inicialización k-means++ y reinicios.
3. [VLAD](vpr/vlad.py) por sumas y conteos. Se evita construir todas las restas entre parches y centros.
4. [Búsqueda por coseno y Recall@N](vpr/retrieval.py), con [BoVW y VLAD-SIFT](vpr/baselines.py) como alternativas clásicas.
5. [Reordenamiento](vpr/rerank.py) por correspondencias SIFT o XFeat compatibles con una semejanza o una matriz fundamental.
6. [Localización](vpr/localizer.py) compartida entre la [interfaz web](vpr/demo.py), la evaluación y [ROS 2](ros2/README.md).

Puedes evaluar la muestra con `python -m vpr.localizer eval --map maps/demo.pt --route examples/campus --device cpu`. Para las pruebas usa `python -m pip install -r requirements-dev.txt` y `python -m pytest -q`.

**Autoría.** Sebastián Calderón. Implementación independiente del método publicado por Keetha et al. La prueba de razón y el RANSAC de semejanza adaptan trabajo previo de emparejamiento de imágenes. [DINOv2](https://github.com/facebookresearch/dinov2) y [XFeat](https://github.com/verlab/accelerated_features) se utilizan preentrenados. OpenCV proporciona SIFT y la estimación robusta de la matriz fundamental. Los pesos, el código de los modelos y las imágenes de los conjuntos públicos se obtienen por separado.
