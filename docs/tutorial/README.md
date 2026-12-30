# Cómo usar 3decker-NX: tutorial paso a paso

> **¿Prefieres verlo paso a paso, con el lugar donde tocar marcado?** Abre el [tutorial interactivo](https://3decker.github.io/3decker-NX/tutorial/). Esta guía tiene más detalle, por ejemplo para preparar juegos en la PC.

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
8. [Traer tus partidas de Peanuts Native (u otro emulador)](#8-traer-tus-partidas-de-peanuts-native-u-otro-emulador)
9. [Si algo sale mal](#9-si-algo-sale-mal)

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
| `3decker-nx-mali-<versión>.apk` | Teléfonos con GPU Mali o PowerVR (MediaTek Dimensity, Exynos, Google Pixel: Tensor y Pixel 10). Solo Switch 1. |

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
   Si no tienes una, toca **Crear la carpeta de juegos de la app**: crea `3decker-NX/Games` en tu teléfono y te dice cómo poner tus juegos ahí.
3. **Firmware:** elige la carpeta o el `.zip` de tu firmware.

<!-- FOTO: img/03-primera-pantalla.jpg — la primera pantalla con Keys, Game folder y Firmware -->

Cuando los tres están listos, aparece tu biblioteca con las portadas de tus juegos.

<p align="center"><img src="img/03-biblioteca.jpg" alt="La biblioteca de 3decker-NX con las portadas de los juegos" width="620"></p>

Cada portada dice cómo está el juego: con ✓ está listo para jugar; con el martillo 🔨 (**Not prepared yet**) falta prepararlo. Las
pestañas de arriba (**All**, **Ready**, **Not prepared yet**) filtran la lista.

<p align="center"><img src="img/03-biblioteca-2.jpg" alt="Juegos con el martillo: falta prepararlos" width="620"></p>

> **Consejo:** guarda tus juegos en una carpeta fácil de encontrar, por ejemplo `Download/Juegos`. Así los ves todos de una vez.

## 4. Jugar un juego de Switch 1

Los juegos de Switch 1 se manejan desde la pantalla principal de 3decker-NX.

### 4.1 Agregar el juego

Si el juego está en tu carpeta de juegos, **aparece solo** en la biblioteca: no tienes que hacer nada.

Si está en otro lugar, toca el botón redondo **+** abajo a la derecha (desde 3decker-NX 1.3.1), di si es **una carpeta** (con
`base/`, y `updates/` si tiene) o **un archivo `.nup`/`.nsp`**, y elígelo.

<!-- FOTO: img/04-add-game.jpg — el botón + de Switch 1 (1.3.1) -->

#### Si ya tienes una carpeta con tu `.nup`

No hay que descomprimir ni convertir nada.

1. Copia la carpeta a tu teléfono o a la tarjeta SD.
2. En la pantalla principal, con **Switch 1** elegido, toca el botón **+**.
3. Toca **Una carpeta (con tu .nup, o con base/, y updates/ si hay)**.
4. Entra en tu carpeta, toca **Usar esta carpeta** y luego **Permitir**.
5. Si hay un solo juego, la app te ofrece **Preparar** enseguida. Si hay varios, los agrega todos y los preparas uno por uno.

- **No borres ni muevas el `.nup`.** La app no lo copia: lo lee donde está, también después de prepararlo.
- **Espacio libre:** al menos 2 GB para prepararlo.
- **Actualización y DLC:** pueden venir dentro del `.nup` del juego o en otros `.nup` de la **misma carpeta** (desde 3decker-NX 2.1). La app
  los une al preparar, si le diste acceso a todos los archivos.
- **¿Sacaste la actualización después?** Ponla en esa carpeta y **prepara el juego otra vez**. Hasta entonces sigue en la versión que ya
  tenía. Tus partidas se conservan.
- **¿Solo te deja elegir un archivo o copiar la carpeta?** Falta el acceso a archivos: toca **Permitir acceso a todos los archivos**, o
  elige directamente el `.nup`.
- **¿La carpeta es un paquete que preparaste en tu PC** (tiene un `pack.tsv` y ningún `.nup`)? Ese no se agrega con **+**: ve a la
  [sección 7.6](#76-importar-el-paquete-en-3decker-nx).

<!-- FOTO: img/04-carpeta-nup.jpg — tras tocar + en Switch 1: «Agregar juego: tu volcado es…», con la opción de carpeta -->
<!-- FOTO: img/04-usar-carpeta.jpg — el selector de Android dentro de la carpeta del .nup, con «Usar esta carpeta» -->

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

#### Si ya tienes una carpeta con tu `.nup`

En Switch 2 se elige el archivo, no la carpeta.

1. Copia la carpeta a tu teléfono o a la tarjeta SD.
2. En la sección Switch 2, toca el botón **+**.
3. Entra en tu carpeta y toca el **`.nup` del juego** (no el de la actualización ni el de un DLC).
4. Toca **Preparar**.

- **Actualización y DLC en otros `.nup`:** déjalos en la **misma carpeta** que el del juego. La app los encuentra sola y los usa con él,
  si le diste acceso a todos los archivos. Sin ese acceso solo ve el archivo que elegiste, y te lo dice (desde 3decker-NX 2.1).
- **¿Sacaste la actualización después?** Ponla en esa carpeta, toca **+** y elígela. La app dice **Añadido a** y el nombre del juego:
  toca **Preparar** otra vez. Tus partidas se conservan.
- **No borres ni muevas esos archivos.** La app no los copia: los lee donde están.
- **Espacio libre:** al menos 2 GB junto al juego para prepararlo.
- **¿La carpeta es un paquete que preparaste en tu PC?** Ve a la [sección 7.6](#76-importar-el-paquete-en-3decker-nx).

<!-- FOTO: img/05-elegir-nup.jpg — el selector de archivos de Switch 2 dentro de la carpeta, con el .nup del juego (y el de la actualización) a la vista -->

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
| **Límite de fps** | Panel del juego / página del juego › Gráficos | 30 fps estables se sienten más fluidos (y calientan menos) que 25–35 variables. |
| **Zoom to fill** | Ajustes de imagen del juego | Llena la pantalla sin deformar la imagen (útil en pantallas altas o plegables). |
| **Background pipelines** | Página del juego (Switch 2) | Encendido por defecto: menos congeladas la primera vez que ves algo. |
| **Predict unseen pipelines** | Página del juego (Switch 2) | Menos tirones al visitar lugares nuevos; alarga un poco la primera carga. |
| **Saves** | Página del juego › Saves | Respaldar, restaurar e importar partidas (también de Peanuts Native: [sección 8](#8-traer-tus-partidas-de-peanuts-native-u-otro-emulador)). |

<p align="center"><img src="img/06-gpu-driver.jpg" alt="Ajustes › GPU driver: los drivers instalados y dónde bajar más" width="620"></p>

> **Consejo de temperatura:** el teléfono baja su velocidad cuando se calienta y el juego se traba. Juega desconectado del cargador
> cuando puedas, quítale la funda y usa un límite de fps.

## 7. Preparar juegos en la PC (herramienta pc-prep)

Preparar un juego grande en el teléfono puede tardar horas. Una PC con Windows hace lo mismo en minutos:

| Juego | En el teléfono | En una PC |
|---|---|---|
| Kirby and the Forgotten Land NS2 | unas 3 h | unos 17 min |
| Mario vs. Donkey Kong | — | menos de 2 min |

La PC prepara el juego con **las mismas herramientas que trae la APK**, así que el teléfono acepta el paquete como si lo hubiera
hecho él. Después lo pasas al teléfono e importas el paquete, y el juego queda listo para jugar.

**En resumen:** instalas 3 programas (una sola vez) › descargas la herramienta › preparas el juego en la PC › copias la carpeta
al teléfono › **Import pack…** › juegas.

### 7.1 Lo que necesitas

- **Una PC con Windows 10 u 11 de 64 bits**, con unos GB libres en el disco donde está el juego.
- **La APK de 3decker-NX de la misma versión que tienes instalada** en tu teléfono, por ejemplo `3decker-nx-1.3.1.apk`. Si no la
  guardaste, bájala otra vez de la página de [Releases](https://github.com/3decker/3decker-NX/releases).
- **El juego en `.nup` o como carpeta de dump.** Los `.nsp` y `.xci` vienen cifrados y la PC no los puede leer.
- **Un cable USB** para pasar el paquete al teléfono.

### 7.2 Instalar los programas (una sola vez)

Instala estos tres programas gratuitos. Después de instalarlos, **cierra y vuelve a abrir** cualquier ventana de PowerShell que
tengas abierta.

1. **Python 3.14**: bájalo de [python.org](https://www.python.org/downloads/windows/) (*Windows installer, 64-bit*). En la primera
   pantalla del instalador marca **Add python.exe to PATH** y luego **Install Now**.
2. **.NET 10 SDK**: abre PowerShell (botón Inicio › escribe **PowerShell** › Enter) y pega:

   ```powershell
   winget install Microsoft.DotNet.SDK.10
   ```

3. **Vulkan SDK**: bájalo de [vulkan.lunarg.com](https://vulkan.lunarg.com/sdk/home#windows) e instálalo con las opciones que trae.
   La herramienta lo usa para revisar los shaders.

### 7.3 Descargar la herramienta

1. Entra a la página de [Releases](https://github.com/3decker/3decker-NX/releases) y abre la versión que tienes instalada.
2. Abajo, en **Assets**, descarga **Source code (zip)**.
3. Descomprime el zip: clic derecho › **Extraer todo…**. Por ejemplo, en tu carpeta **Descargas**.
4. Abre la carpeta descomprimida y entra a **tools › pc-prep**.

> **Usa siempre la herramienta de la misma versión que tu APK.** Cuando actualices la app, descarga también esta carpeta otra vez.
> Desde la 1.7.3 la APK trae las listas de shaders comprimidas y una carpeta más vieja no las sabe leer: se detiene con un error
> (`UnicodeDecodeError`). La carpeta nueva también sirve con las APK anteriores.

<!-- FOTO: img/07-carpeta-pc-prep.png — la carpeta tools\pc-prep en el Explorador -->

### 7.4 Preparar el juego en la PC

1. Dentro de la carpeta **pc-prep**, haz clic derecho en un espacio vacío › **Abrir en Terminal**.
2. Copia este comando en el Bloc de notas y cambia **las dos rutas** por las tuyas:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\prep.ps1 -Game "RUTA DEL JUEGO" -Apk "RUTA DE LA APK"
   ```

   Ejemplo real:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\prep.ps1 -Game "D:\Juegos\Mario vs. Donkey Kong.nup" -Apk "$env:USERPROFILE\Downloads\3decker-nx-1.3.1.apk"
   ```

   `$env:USERPROFILE\Downloads` es tu carpeta **Descargas**: si la APK está ahí, puedes dejar esa parte tal cual.

   > **Truco para las rutas:** en el Explorador, haz clic derecho en el archivo › **Copiar como ruta de acceso**, y pégala en el
   > comando. Ya trae las comillas, así que borra las comillas del ejemplo antes de pegarla.

3. Pega el comando en la Terminal y presiona **Enter**.
4. Espera. La primera vez tarda un minuto extra preparando las herramientas. Mientras trabaja va mostrando el avance.
5. Al final verás cuánto tardó y **dónde quedó el paquete**, en una carpeta con el número del juego (su *title ID*):

   ```
   D:\3decker-pc\packs\0100B99019412000
   ```

   La carpeta `3decker-pc` se crea en **el mismo disco donde está el juego**.

<!-- FOTO: img/07-powershell-inicio.png — el comando corriendo -->
<!-- FOTO: img/07-powershell-fin.png — el final, con el tiempo y la carpeta del paquete -->

### 7.5 Copiar el paquete al teléfono

1. Conecta el teléfono a la PC con el cable USB.
2. En el teléfono, toca el aviso de USB y elige **Transferir archivos**.
3. En la PC, abre la carpeta `3decker-pc\packs` y **copia la carpeta con el número del juego** (la carpeta entera).
4. En el Explorador, entra al teléfono › **Almacenamiento interno** › **Download** y **pega** la carpeta ahí.
5. Espera a que termine de copiar.

### 7.6 Importar el paquete en 3decker-NX

1. Abre **3decker-NX**. El juego tiene que estar en tu lista (aunque diga que falta prepararlo). Si no aparece, agrégalo con el
   botón **+** de abajo a la derecha.
2. **No le des Build.** Toca el juego y entra a sus opciones (**Manage**).
3. En la sección **Pack**, toca **Import pack…**.
4. Elige la carpeta que copiaste: **Download** › la carpeta con el número del juego. Si el teléfono pregunta, toca **Usar esta carpeta** y luego **Permitir**.
5. Cuando termine, el juego aparece **listo para jugar**. ¡A jugar!

Ya puedes borrar del teléfono la carpeta que copiaste a **Download**: la app guarda su propia copia del paquete.

<!-- FOTO: img/07-import-pack.jpg — Manage › Pack › Import pack… -->
<!-- FOTO: img/07-listo-en-telefono.jpg — la tarjeta del juego lista para jugar -->

### 7.7 Si algo sale en rojo

La herramienta explica en rojo qué falta. Lo más común:

| Mensaje | Qué hacer |
|---|---|
| `No such APK` o la ruta del juego no existe | Revisa las rutas del comando. Usa **Copiar como ruta de acceso** (7.4). |
| `Python 3.14 was not found` | Instala Python 3.14 (7.2) y abre la Terminal de nuevo. |
| `.NET 10 SDK is missing` | Corre `winget install Microsoft.DotNet.SDK.10` y abre la Terminal de nuevo. |
| `spirv-val.exe (SPIRV-Tools) was not found` | Instala el Vulkan SDK (7.2) y abre la Terminal de nuevo. |
| Dice que el juego es Unreal con **Oodle** | Agrega `-CodeOnly` al final del comando. La PC prepara el código y el teléfono termina los shaders con **Build**. |
| `running scripts is disabled` | Escribe el comando completo como está arriba, empezando con `powershell -ExecutionPolicy Bypass`. |

Cada vez que corres la herramienta se guarda un registro en `3decker-pc\logs\`. Si pides ayuda, comparte ese archivo; **nunca
compartas el paquete**.

### 7.8 Bueno saber

- **Misma versión siempre.** El paquete sirve solo para la versión de la app con la que se hizo. Si actualizas 3decker-NX, prepara
  el juego otra vez con la APK nueva.
- **No toca tu juego.** Todo se guarda en `3decker-pc`, en el mismo disco del juego: paquetes, registros y archivos de trabajo.
  Puedes borrar `3decker-pc\games` y `3decker-pc\packs` cuando ya no los necesites.
- **Los paquetes nunca se comparten:** contienen el código de tu juego.

#### Para usuarios avanzados: copiar con adb

Si tienes [adb](https://developer.android.com/tools/releases/platform-tools) y la **Depuración USB** activada, la herramienta puede
copiar el paquete sola, sin Import pack:

- `-FromPhone` en lugar de `-Apk "…"`: toma la app instalada en el teléfono, así siempre es la misma versión.
- `-Push` al final: copia el paquete al teléfono cuando termina (cierra el juego en el teléfono antes).
- `-PushOnly`: solo copia un paquete que ya preparaste. Con `-DryRun` muestra lo que haría, sin copiar nada.

```powershell
powershell -ExecutionPolicy Bypass -File .\prep.ps1 -Game "D:\Juegos\Mario vs. Donkey Kong.nup" -FromPhone -Push
```

## 8. Traer tus partidas de Peanuts Native (u otro emulador)

Android no deja que una app lea las carpetas privadas de otra. Por eso el paso es siempre el mismo: **primero sacas una copia de
la partida** en la otra app, y **después la importas** en 3decker-NX.

> **Importante:** si desinstalas Peanuts Native antes de sacar la copia, Android borra sus partidas. Saca la copia primero.

### 8.1 Sacar la copia en Peanuts Native

1. Abre **Peanuts Native** y mantén presionada la portada del juego para abrir su página.
2. En la sección **Saves**, toca **Back up saves**.
3. Peanuts Native guarda la copia en una de dos formas (el texto debajo de **Back up saves** dice cuál):
   - **Una carpeta junto a tus juegos:** `save-backups` › `<número del juego>`, dentro de tu carpeta de juegos. Por ejemplo
     `Download/Juegos/save-backups/0100ECD018EBE000`. Cada vez que respaldas se agrega una copia con su fecha y hora.
   - **Un archivo `.zip`** en la carpeta que elijas.

Si la partida está en **otro teléfono**, pasa esa carpeta o ese `.zip` al teléfono donde juegas (con Quick Share, Google Drive o
la PC).

### 8.2 Importarla en 3decker-NX

1. Abre **3decker-NX** y mantén presionada la portada del **mismo juego**. **No lo abras todavía.**
2. En la sección **Saves**, toca **Import save**.
3. Elige según lo que tengas:
   - **Una carpeta:** toca **A save folder** y elige la carpeta del número del juego (`save-backups` › `0100ECD018EBE000`). Toca
     **Usar esta carpeta** y luego **Permitir**.
   - **Un `.zip`:** toca **A .zip** y elige el archivo.
4. Si la carpeta tiene varias copias, 3decker-NX muestra la lista con fecha y hora. **La de arriba es la más reciente**: elígela.
5. Confirma. Si ya tenías una partida en 3decker-NX, primero se guarda una copia de ella, así que no pierdes nada.
6. Abre el juego y carga tu partida.

### 8.3 Errores comunes

| Lo que pasa | Por qué | Qué hacer |
|---|---|---|
| "That is a game pack, not a save" | Elegiste el `peanuts-pack-….zip`: es el **juego preparado**, no la partida | Ese archivo va en **Pack › Import pack…**. Para la partida, sigue 8.1 |
| El juego empieza sin partida | Importaste en otro juego, o elegiste una carpeta que no es la del juego | Repite 8.2 en el juego correcto, eligiendo la carpeta con el número del juego |
| No encuentras `save-backups` | Peanuts Native guardó la copia como `.zip`, o tu carpeta de juegos es otra | Mira el texto debajo de **Back up saves** en Peanuts Native: dice dónde quedó |

> **Consejo:** en 3decker-NX también puedes usar **Back up saves** de vez en cuando. Las copias quedan junto a tus juegos y no se
> borran si desinstalas la app.

## 9. Si algo sale mal

- **El juego no aparece:** revisa que esté en tu carpeta de juegos, o agrégalo con el botón **+**.
- **"La app ya no puede abrir…" o "No se encontraron los archivos del juego":** el `.nup` se movió, se renombró o se borró. Vuelve a ponerlo donde
  estaba, o elígelo otra vez.
- **Te pide renombrar el archivo:** el nombre tiene que terminar en `.nup`, en minúsculas.
- **"Unsupported version" (Switch 2):** tu juego tiene otra versión que la soportada. Actualízalo a la versión de la lista, o usa
  **Try anyway**.
- **"The file is damaged":** el archivo se copió mal. Cópialo otra vez desde tu PC o tu respaldo.
- **Pantalla negra o gráficos raros:** prueba otro **GPU driver** (Ajustes › GPU driver).
- **El juego va lento o se traba:** pon un límite de fps, deja que el teléfono se enfríe y revisa la [sección 6](#6-ajustes-que-vale-la-pena-conocer).
- **Para reportar un problema:** abre un issue en GitHub con tu teléfono, la versión de la app, el driver y el registro del juego.
