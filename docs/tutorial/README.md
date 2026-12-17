# Cómo usar 3decker-NX: tutorial paso a paso

Esta guía te lleva desde instalar la app hasta jugar tu primer juego de **Switch 1** y de **Switch 2**. Al final explica la
herramienta de PC para preparar juegos más rápido.

> **Antes de empezar:** 3decker-NX no trae juegos, keys ni firmware. Necesitas tus propias copias, sacadas de tu propia consola.
> Nunca compartas los juegos ni lo que la app prepara a partir de ellos.

<!-- Fotos: en img/, tomadas en un Galaxy Z Fold 6 con 3decker-NX 1.3.0. Las que faltan siguen marcadas con un comentario FOTO. -->

## Índice

1. [Lo que necesitas](#1-lo-que-necesitas)
2. [Instalar 3decker-NX](#2-instalar-3decker-nx)
3. [Primera vez: keys, firmware y carpeta de juegos](#3-primera-vez-keys-firmware-y-carpeta-de-juegos)
4. [Jugar un juego de Switch 1](#4-jugar-un-juego-de-switch-1)
5. [Jugar un juego de Switch 2](#5-jugar-un-juego-de-switch-2)
6. [Ajustes que vale la pena conocer](#6-ajustes-que-vale-la-pena-conocer)
7. [Preparar juegos en la PC (herramienta pc-prep)](#7-preparar-juegos-en-la-pc-herramienta-pc-prep)
8. [Si algo sale mal](#8-si-algo-sale-mal)

---

## 1. Lo que necesitas

| | Mínimo | Recomendado |
|---|---|---|
| Android | 13 (la APK **Legacy** corre desde Android 10) | 14 o más nuevo |
| GPU | Snapdragon (Adreno) con Vulkan 1.3 | Adreno 7xx u 8xx |
| RAM | 8 GB | 12 GB (16 GB para Mario Kart World) |
| Espacio libre | el tamaño del juego + unos GB | |

Además:
- Tu archivo **`prod.keys`** y tu **firmware** (una carpeta o un `.zip`), los dos de tu consola.
- Tus juegos: **NSP, XCI, NSZ, XCZ**, una **carpeta de dump** o un **`.nup`** (el formato habitual para juegos de Switch 2).

**¿Qué APK bajo?** En la [página de versiones](https://github.com/3decker/3decker-NX/releases) hay tres:

| APK | Para quién |
|---|---|
| `3decker-nx-<versión>.apk` | La normal: Snapdragon, Android 13+. Switch 1 **y** Switch 2. |
| `3decker-nx-legacy-<versión>.apk` | Teléfonos Snapdragon con Android 10, 11 o 12. Solo Switch 1. |
| `3decker-nx-mali-<versión>.apk` | Teléfonos con GPU Mali (MediaTek Dimensity, Exynos, Tensor). Solo Switch 1. |

Si no sabes cuál, baja la normal. Si tu teléfono no la puede usar, la app te lo dice al abrir un juego.

## 2. Instalar 3decker-NX

1. Baja la APK desde la página de versiones en tu teléfono.
2. Ábrela. Si Android lo pide, permite **instalar apps de esta fuente**.
3. Abre **3decker-NX**. Cuando pida **acceso a todos los archivos**, acéptalo: así la app puede leer tus juegos donde estén.

<!-- FOTO: img/02-instalar.jpg — la pantalla de Android pidiendo acceso a todos los archivos -->

Las versiones nuevas llegan solas: la app avisa cuando hay una actualización y la instala sobre la anterior, sin borrar tus juegos ni
tus partidas.

## 3. Primera vez: keys, firmware y carpeta de juegos

La primera pantalla te pide tres cosas. Las keys y el firmware son obligatorios antes de preparar cualquier juego.

1. **Keys:** toca y elige tu archivo `prod.keys`.
2. **Game folder (carpeta de juegos):** elige la carpeta donde guardas tus juegos. La app los muestra todos en la biblioteca.
3. **Firmware:** elige la carpeta o el `.zip` de tu firmware.

<!-- FOTO: img/03-primera-pantalla.jpg — la primera pantalla con Keys, Game folder y Firmware -->

Cuando los tres están listos, aparece tu biblioteca con las portadas de tus juegos.

<p align="center"><img src="img/03-biblioteca.jpg" alt="La biblioteca de 3decker-NX con las portadas de los juegos" width="620"></p>

Cada portada dice cómo está el juego: con ✓ está listo para jugar; con el martillo 🔨 (**Build needed**) falta prepararlo. Las
pestañas de arriba (**All**, **Ready**, **Build needed**) filtran la lista.

<p align="center"><img src="img/03-biblioteca-2.jpg" alt="Juegos con el martillo: falta prepararlos" width="620"></p>

> **Consejo:** guarda tus juegos en una carpeta fácil de encontrar, por ejemplo `Download/Juegos`. Así los ves todos de una vez.

## 4. Jugar un juego de Switch 1

Los juegos de Switch 1 se manejan desde la pantalla principal de 3decker-NX.

### 4.1 Agregar el juego

Si el juego está en tu carpeta de juegos, **aparece solo** en la biblioteca: no tienes que hacer nada.

Si está en otro lugar, toca el botón redondo **+** abajo a la derecha (desde 3decker-NX 1.3.1), di si es **una carpeta** (con
`base/`, y `updates/` si tiene) o **un archivo `.nup`/`.nsp`**, y elígelo.

<!-- FOTO: img/04-add-game.jpg — el botón + de Switch 1 (1.3.1) -->

### 4.2 Prepararlo (solo la primera vez)

Cada juego se **prepara una sola vez**: la app adapta su código al teléfono y traduce sus shaders (los gráficos) para tu GPU.

1. Toca la portada del juego (la que tiene el martillo 🔨) y luego **Build**.
2. Deja el teléfono **cargando**. La app trabaja en segundo plano: puedes salir de ella.
3. Según el juego tarda de unos minutos a cerca de una hora. Los juegos que dibujan con su propio Vulkan (Super Mario Galaxy 1 y
   2) terminan en menos de un minuto.

<!-- FOTO: img/04-prepare.jpg — la tarjeta del juego con el botón Prepare -->
<!-- FOTO: img/04-preparando.jpg — el progreso de la preparación -->

> **¿Tienes PC con Windows?** Puedes preparar el juego ahí, muchas veces más rápido: ve a la [sección 7](#7-preparar-juegos-en-la-pc-herramienta-pc-prep).

### 4.3 Jugar

Cuando termina, toca la portada del juego para jugar.

- **Panel del juego:** desde el juego puedes abrir el panel para cambiar ajustes en vivo (modo portátil o dock, resolución,
  límite de fps y más).
- **Página del juego:** mantén presionada la portada para abrir sus ajustes, mods y trucos, partidas guardadas y almacenamiento.

<p align="center"><img src="img/04-jugando.jpg" alt="Super Mario Galaxy 2 corriendo en 3decker-NX, con Bowser sobre el castillo" width="760"></p>
<p align="center"><sub>Super Mario Galaxy 2 en un Galaxy Z Fold 6: 60 fps, con generación de cuadros a 120.</sub></p>
<p align="center"><img src="img/04-pagina-juego.jpg" alt="La página de un juego: Play, Graphics, Saves, Controls, Build y más" width="620"></p>

> **Después de actualizar la app**, conviene volver a preparar tus juegos: mantén presionada la portada › **Build** ›
> **Rebuild**.

## 5. Jugar un juego de Switch 2

Los juegos de Switch 2 tienen su propia sección dentro de la app (basada en Asterwake).

### 5.1 Abrir la sección Switch 2

En la barra de la pantalla principal, toca el botón **Switch 2**.

<p align="center"><img src="img/05-boton-switch2.jpg" alt="El botón Switch 2 en la barra de arriba de la pantalla principal" width="620"></p>
<p align="center"><img src="img/05-inicio-switch2.jpg" alt="La sección Switch 2 con Mario Kart World y Kirby; el botón + abajo a la derecha" width="620"></p>

### 5.2 Agregar el juego

1. Toca el botón redondo **+** abajo a la derecha (se ve en la foto de arriba).
2. Elige el archivo del juego (normalmente un `.nup`). Si es una carpeta de dump, elige cualquier archivo dentro de ella.

> **El juego debe estar en la versión que la app soporta.** La lista está en el [README](../../README.md#about-this-fork)
> (por ejemplo Mario Kart World 1.8.0 o 1.9.0, Kirby and the Forgotten Land 1.1.0). Si tu versión no está, la app lo dice y ofrece
> **Try anyway** (intentarlo de todos modos, pueden faltar gráficos).

### 5.3 Prepararlo

1. Toca **Prepare**.
2. Deja el teléfono **cargando** y la app trabajando. Los juegos de Switch 2 son grandes: Mario Kart World tarda unos 11 minutos;
   Kirby, horas en el teléfono (unos 17 minutos en una PC, ver sección 7).
3. Si el archivo está dañado, la app ahora lo dice claro: **vuelve a copiarlo** desde tu PC o tu respaldo.

<!-- FOTO: img/05-prepare.jpg -->
<!-- FOTO: img/05-preparando.jpg -->

### 5.4 Jugar

Toca **Play**. La primera vez que abres un juego (y otra vez si cambias de GPU driver o de versión del juego), la app pasa por
**Compiling pipelines**: prepara los gráficos para tu GPU, por lo general en uno o dos minutos. Las siguientes veces entra directo.
Con **Skip** el juego empieza ya, pero puede trabarse un poco mientras termina en segundo plano.

<p align="center"><img src="img/05-compiling.jpg" alt="La pantalla Compiling pipelines, con el porcentaje y el botón Skip" width="620"></p>
<p align="center"><img src="img/05-jugando.jpg" alt="Mario Kart World corriendo en 3decker-NX" width="760"></p>
<p align="center"><sub>Mario Kart World en un Galaxy Z Fold 6: 30 fps, con generación de cuadros a 60.</sub></p>

Cada juego tiene su página de ajustes: **Performance** (lo recomendado para tu teléfono, o a tu gusto), imagen (resolución,
escalado, aspecto), partidas y almacenamiento.

<p align="center"><img src="img/05-game-settings.jpg" alt="Los ajustes de Mario Kart World: Performance, Recommended y la sección Picture" width="620"></p>

## 6. Ajustes que vale la pena conocer

| Ajuste | Dónde | Para qué |
|---|---|---|
| **GPU driver** | Ajustes › GPU driver, o los ajustes de cada juego | Turnip suele ir más rápido que el driver de fábrica. La app puede bajarlo. |
| **Límite de fps** | Panel del juego / Game settings | 30 fps estables se sienten más fluidos (y calientan menos) que 25–35 variables. |
| **Zoom to fill** | Ajustes de imagen del juego | Llena la pantalla sin deformar la imagen (útil en pantallas altas o plegables). |
| **Background pipelines** | Game settings (Switch 2) | Encendido por defecto: menos congeladas la primera vez que ves algo. |
| **Predict unseen pipelines** | Game settings (Switch 2) | Menos tirones al visitar lugares nuevos; alarga un poco la primera carga. |
| **Saves** | Página del juego › Saves | Respaldar, restaurar e importar partidas. |

<p align="center"><img src="img/06-gpu-driver.jpg" alt="Ajustes › GPU driver: los drivers instalados y dónde bajar más" width="620"></p>

> **Consejo de temperatura:** el teléfono baja su velocidad cuando se calienta y el juego se traba. Juega desconectado del cargador
> cuando puedas, quítale la funda y usa un límite de fps.

## 7. Preparar juegos en la PC (herramienta pc-prep)

Preparar un juego grande en el teléfono puede tardar horas. Una PC con Windows hace lo mismo mucho más rápido:

| Juego | En el teléfono | En una PC |
|---|---|---|
| Kirby and the Forgotten Land NS2 | unas 3 h | unos 17 min |
| Mario vs. Donkey Kong | — | menos de 2 min |

La herramienta usa **las mismas herramientas que trae tu APK**, así el teléfono acepta el paquete como si lo hubiera hecho él.

### 7.1 Instalar lo necesario (una sola vez)

1. **Python 3.14** desde python.org (instalador de Windows, 64-bit). Marca **Add python.exe to PATH**.
2. **.NET 10 SDK**: abre PowerShell y escribe `winget install Microsoft.DotNet.SDK.10`.
3. **SPIRV-Tools**: instala el Vulkan SDK, o copia la carpeta `bin` de SPIRV-Tools a `3decker-pc\spirv-tools\` en el disco de tus
   juegos.
4. **adb** (para pasar el paquete al teléfono): las [Platform Tools de Android](https://developer.android.com/tools/releases/platform-tools).
   En el teléfono, activa **Depuración USB** en las Opciones de desarrollador.
5. Baja este repositorio (botón **Code › Download ZIP** en GitHub) y descomprímelo. La herramienta está en `tools\pc-prep\`.

<!-- FOTO: img/07-carpeta-pc-prep.png — la carpeta tools\pc-prep en el Explorador -->

### 7.2 Preparar un juego

1. Conecta el teléfono por USB (con 3decker-NX instalado) y acepta la depuración USB si pregunta.
2. Abre PowerShell en la carpeta `tools\pc-prep` (en el Explorador: clic derecho › **Abrir en Terminal**).
3. Escribe, cambiando la ruta por la de tu juego:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\prep.ps1 -Game "E:\Juegos\Kirby.nup" -FromPhone
   ```

   `-FromPhone` toma la app instalada en tu teléfono, para que el paquete sea de tu misma versión. Si no tienes el teléfono
   conectado, usa `-Apk "ruta\a\3decker-nx-<versión>.apk"` con **la misma versión** que tienes instalada.
4. Espera. La primera vez tarda un minuto extra en preparar las herramientas. Al final dice cuánto tardó y dónde quedó el paquete
   (por ejemplo `E:\3decker-pc\packs\<title ID>`).

<!-- FOTO: img/07-powershell-inicio.png — el comando corriendo -->
<!-- FOTO: img/07-powershell-fin.png — el final, con el tiempo y la carpeta del paquete -->

### 7.3 Pasar el paquete al teléfono

1. **Cierra el juego** en el teléfono.
2. Corre el mismo comando con **`-PushOnly`** al final (o pon **`-Push`** desde el principio para que lo copie al terminar):

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\prep.ps1 -Game "E:\Juegos\Kirby.nup" -FromPhone -PushOnly
   ```

   Antes de copiar revisa que el teléfono tenga la misma versión de la app. Con **`-DryRun`** solo muestra lo que haría, sin copiar
   nada.
3. Abre 3decker-NX: la tarjeta del juego ya muestra **Play**, sin preparar nada en el teléfono.

<!-- FOTO: img/07-listo-en-telefono.jpg — la tarjeta del juego lista para jugar -->

### 7.4 Bueno saber

- **Misma versión siempre.** Si actualizas la app, vuelve a preparar en la PC con la versión nueva.
- **Juegos Unreal con compresión Oodle** (por ejemplo Yoshi and the Mysterious Book) no se pueden preparar del todo en Windows. La
  herramienta lo dice. Con **`-CodeOnly`** prepara la parte del código (la más lenta en esos juegos) y el teléfono hace los shaders.
- No escribe nada junto a tu juego: todo va a `3decker-pc` en el mismo disco (paquetes, registros y archivos de trabajo). Necesita
  unos GB libres por juego.
- **Los paquetes nunca se comparten:** tienen código del juego.

## 8. Si algo sale mal

- **El juego no aparece:** revisa que esté en tu carpeta de juegos, o agrégalo con el botón **+**.
- **"Unsupported version" (Switch 2):** tu juego tiene otra versión que la soportada. Actualízalo a la versión de la lista, o usa
  **Try anyway**.
- **"The file is damaged":** el archivo se copió mal. Cópialo otra vez desde tu PC o tu respaldo.
- **Pantalla negra o gráficos raros:** prueba otro **GPU driver** (Ajustes › GPU driver).
- **El juego va lento o se traba:** pon un límite de fps, deja que el teléfono se enfríe y revisa la [sección 6](#6-ajustes-que-vale-la-pena-conocer).
- **Para reportar un problema:** abre un issue en GitHub con tu teléfono, la versión de la app, el driver y el registro del juego.
