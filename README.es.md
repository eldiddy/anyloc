# AnyLoc para robots móviles · Reproducción independiente y extensiones

[English](README.md) · [Experimentos](docs/experiments.md) · [Resultados](docs/results.md) · [Rutas propias](docs/usage.md) · [ROS 2](ros2/README.md)

Nikhil Keetha y sus colaboradores propusieron **AnyLoc** en [*AnyLoc: Towards Universal Visual Place Recognition*](https://arxiv.org/abs/2308.00688). Este proyecto es mi reproducción independiente y no oficial de la variante DINOv2–VLAD. Los autores mantienen la [implementación oficial](https://github.com/AnyLoc/AnyLoc).

¿Puede un robot reconocer un lugar que visitó otro día? A partir de una sola foto, el sistema busca en un mapa de imágenes de referencia y devuelve la posición de la imagen elegida.

- **Qué reproduje.** Usé DINOv2 preentrenado con sus pesos fijos. Implementé desde cero la extracción de características de los parches, el aprendizaje del vocabulario visual, la agregación VLAD y la búsqueda por coseno.
- **Qué optimicé.** Proceso el k-means esférico por bloques y calculo VLAD por lotes a partir de sumas y conteos por centro. Cuando solo necesito descriptores de parches, detengo DINOv2 en el último bloque solicitado. Así reduzco la memoria intermedia y evito cálculos innecesarios.
- **Qué añadí.** Reordeno los diez primeros candidatos mediante correspondencias SIFT o XFeat y verificación geométrica. También desarrollé una interfaz web y nodos de ROS 2. Evalué el sistema con conjuntos públicos y dos recorridos de un Husarion Panther equipado con una ZED X.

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
5. [Reordenamiento](vpr/rerank.py) por correspondencias geométricas. Con SIFT se estima una semejanza o una matriz fundamental. Con XFeat se usa la matriz fundamental.
6. [Localización](vpr/localizer.py) compartida entre la [interfaz web](vpr/demo.py), la evaluación y [ROS 2](ros2/README.md).

Puedes evaluar la muestra con `python -m vpr.localizer eval --map maps/demo.pt --route examples/campus --device cpu`. Para las pruebas usa `python -m pip install -r requirements-dev.txt` y `python -m pytest -q`.

## Autoría y licencias

**Método original.** Nikhil Keetha, Avneesh Mishra, Jay Karhade, Krishna Murthy Jatavallabhula, Sebastian Scherer, Madhava Krishna y Sourav Garg, [*AnyLoc: Towards Universal Visual Place Recognition*](https://doi.org/10.1109/LRA.2023.3343602), *IEEE Robotics and Automation Letters*, 9(2), 1286–1293. Los autores publican su [código de referencia bajo BSD-3-Clause](https://github.com/AnyLoc/AnyLoc/blob/main/LICENSE).

**Implementación y extensiones de Sebastián Calderón.** El proyecto funciona sin incluir ni requerir el código fuente oficial de AnyLoc. Adapté la prueba de razón y el RANSAC de semejanza de un trabajo previo de emparejamiento de imágenes. Los [resultados](docs/results.md) corresponden a mediciones de este proyecto. La referencia a los autores de AnyLoc reconoce su trabajo sin implicar afiliación ni respaldo.

**Alcance de las licencias.** Este repositorio no tiene una licencia general. El [paquete de ROS 2](ros2/vpr_ros/package.xml) declara BSD-3-Clause en sus metadatos. Las imágenes de muestra y las capturas de pantalla proceden de la [demostración con el Panther](examples/campus/README.md).

**Componentes externos.** El [instalador](scripts/models.sh) descarga las implementaciones de los modelos por separado. Los [modelos estándar de DINOv2 y sus pesos](https://github.com/facebookresearch/dinov2/tree/7764ea0f912e53c92e82eb78a2a1631e92725fc8#license) usados aquí y el [repositorio de XFeat](https://github.com/verlab/accelerated_features/blob/e92685f57f8318b18725c5c8c0bd28c7fe188d9a/LICENSE) utilizan Apache-2.0. [OpenCV](https://opencv.org/license/) proporciona SIFT y la estimación robusta de la matriz fundamental. Cada [conjunto de evaluación](docs/experiments.md#data-layout) se obtiene por separado según las condiciones de su proveedor.
