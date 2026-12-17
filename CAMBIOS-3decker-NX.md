# 3decker-NX: qué lo distingue de Peanuts Native

3decker-NX es un fork privado de Peanuts Native (igawa6, davdxpx y colaboradores), basado en su `main` del 2026-12-15 (versión 0.2.2.1, commit `b208b0cc`). Esta lista recoge todo lo que 3decker-NX tiene y Peanuts no. Estado: 3decker-NX 1.0.1, 2026-12-16; repo privado `3decker/3decker-NX-dev`, rama `3decker-nx`.

## 1. Identidad de la app

- **App propia:** se llama 3decker-NX y su paquete es `dev.threedecker.nx`, así que se instala junto a Peanuts sin reemplazarlo. Tiene su propia llave de firma y versiones propias desde 1.0.0.
- **Créditos:** el README, NOTICE y la página About dan crédito a Peanuts Native, Banana Native, nxnative y Cherry Native (skoghostz).
- **Actualizaciones:** la app busca actualizaciones en el repo de 3decker. Por ahora no hay releases públicas.
- **Semillas de prewarm:** la release genera sus propias semillas de precalentamiento de shaders, porque las privadas de Peanuts no están disponibles.

## 2. Diseño: tema y logo

- **Tema "3decker":** es el tema por defecto, con paleta azul marino, cian y violeta basada en estudios de UI/UX. Lo aplica toda la app, incluidas las barras del sistema.
- **Logo de 3decker-NX** en lugar del cacahuate:
  - ícono de la app, marca dentro de la app, banner del README;
  - pantalla de bienvenida, About, panel inferior, tarjeta vacía de la biblioteca;
  - íconos del riel lateral con un chip de 3 capas y una cruceta.
- **Nombre propio en pantallas:** 81 textos visibles dicen "3decker-NX", entre ellos la configuración inicial, el riel, los ajustes y la ayuda. También cambiaron las etiquetas de Miis y del almacenamiento, y el registro de compilación compartido. Los créditos a Peanuts se mantienen.

## 3. Animación "electricidad en los circuitos"

- **Arranque:** la pantalla de inicio de Android muestra el logo animado (17 cuadros, 1 segundo).
- **El logo cobra vida:** una corriente sube por las capas del logo en el encabezado y destella al volver a la app.
- **Compilar un juego carga el logo:** las capas se iluminan por tercios mientras compila, con una chispa en el borde y la cruceta encendida al terminar.
- **Configuración inicial:** el logo se va cargando con cada paso (acceso, llaves, firmware, juegos).
- **Biblioteca:**
  - una línea de escaneo recorre la lista mientras busca juegos;
  - una chispa rodea la portada del juego que se está compilando.
- **Botones principales:** un destello de luz los recorre al tocarlos.
- **Fondo del tema 3decker:** cuadrícula de circuito, con pulsos que viajan si está activa la opción.
- **Anillo del tema:** gira con un degradado cian, violeta y naranja.
- **Opción nueva "Living circuits"** (Ajustes › Feel): circuitos vivos en el fondo, apagada por defecto. El contador de About se llama "Circuits lit".
- Todo respeta la opción de Android de quitar animaciones.

## 4. Pantalla y generación de cuadros

- **Zoom para llenar la pantalla** (`DM_VK_ZOOM`): agranda la imagen conservando su forma hasta cubrir la pantalla del Fold.
- **Forma de imagen por juego:** filas `aspect_plan` (Rellenar) en Mario Kart 8 Deluxe 4.0.1, Paper Mario: TTYD, Super Mario RPG y Mario & Luigi: Brothership, entre otros.
- **Generación de cuadros (LSFG):**
  - **Pausa en videos** (`DM_LSFG_MOVIE`): no genera cuadros mientras corre un video del juego, para que el sonido no se desfase.
  - **Flujo automático** (`DM_LSFG_AUTOFLOW`): baja la resolución del flujo cuando la GPU va justa.
  - **Tope estable** (`DM_LSFG_CAP_HOLD`): espera 3 segundos antes de cambiar el tope de cuadros generados.
  - **Cuadros quietos** (`DM_LSFG_STILL`): deja de generar cuando la imagen no cambia.
  - **Caché de pipelines propia** (`DM_LSFG_PCACHE`): arranca más rápido la segunda vez.
  - Ritmo de cuadros (`vka_fg_pace.h`) y tope según la frecuencia de la pantalla.
- **Controles táctiles y panel lateral:** cambios de ajustes y de controles.

## 5. Juegos guest Vulkan (los que dibujan con su propio Vulkan)

- **Super Mario Galaxy 1 y 2 funcionan en Android** (perfiles con `baseline 4`), gracias a tres arreglos:
  - **Capacidades de superficie** (`DM_VK_GUEST_SURFACE_CAPS`): el juego ya no se cierra en su propia comprobación de pantalla.
  - **Modelos animados** (`DM_VK_UBO_NONUNIFORM`): los personajes ya no salen rotos en picos.
  - **Strides de shaders** (`DM_VK_GUEST_SPV_STRIDES`): Adreno acepta los shaders que el juego genera.
- **Imagen derecha** (`DM_VK_GUEST_IDENTITY`): la imagen sale derecha y la rota el compositor.
- **Caché de pipelines del juego** (`DM_VK_GUEST_PCACHE`), controlada por Ajustes del juego › Shader cache.
- **Zoom en juegos guest Vulkan** (`DM_VK_GUEST_VIEW_W/H`).
- **Storage buffers** (`DM_VK_SB_PLACE`): se colocan aunque el pool aún no tenga dirección.
- **Diagnóstico:** volcado de shaders (`DM_VK_SPV_DUMP`), y en el log aparece cuando un pipeline se rechaza o un formato de vértice no se puede leer.
- **Import pack** acepta packs de juegos guest Vulkan, que no traen biblioteca de shaders (Kingdom Hearts HD 1.5+2.5).

## 6. Juegos agregados o mejorados

| Juego | ID | Qué se hizo |
|---|---|---|
| Kingdom Hearts Re:Chain of Memories | `010090C022978002` | Perfil nuevo |
| Kingdom Hearts Birth by Sleep Final Mix | `010090C022978004` | Perfil nuevo |
| MARVEL Cosmic Invasion | `010059D020C26000` | Perfil nuevo (guest Vulkan, provisional) y pausa de LSFG en videos |
| Mortal Kombat 1 | `01006560184E6000` | Perfil nuevo, provisional: 27,925 shaders separados en la PC; falta probarlo en el teléfono |
| Yoshi and the Mysterious Book (Switch 2) | `0400245021D2C000` | Perfil de Cherry Native, más dos arreglos de gráficos (17 atributos y colocación de storage buffers). En pausa: faltan personajes |
| Super Mario Galaxy | `010099C022B96000` | Funciona con guest Vulkan (arreglos de la sección 5) y está en la lista de juegos |
| Super Mario Galaxy 2 | `0100FD8022DAA000` | Igual que Galaxy 1 |
| Devil May Cry 3 Special Edition | `01007B600D5BC000` | Agregado a la lista de juegos de la app (el perfil ya existía, como en Cherry Native) |
| Power Rangers: Rita's Rewind | `0100CAC01C2E4000` | Soporte para el update 1.0.4 (v262144) |
| Mario Kart 8 Deluxe | `0100152000022000` | Filas de la versión 4.0.1 y forma de imagen |
| Paper Mario: TTYD, Super Mario RPG, Mario & Luigi: Brothership | | Forma de imagen por juego para el Fold |

## 7. Fuera de la app (en el respaldo, no en el código)

- **Super Mario 3D World + Bowser's Fury:** mod de pantalla 19:16 para el Fold, portado a 1.2.2.
- **Super Mario Galaxy:** mod 4:3 (`WideScreen false`).
- **Mario Kart World 1.9.0:** parche a 30 fps en el pack de Asterwake.
- **Kirby y la Tierra Olvidada NS2:** pack construido en la PC para Asterwake.
- **Herramientas de la PC:** packs en paralelo (carpeta `asterwake-pc` de la PC) y stage del builder (carpeta `nxstage\stage` de la PC).

## 8. Pendiente

- Probar Mortal Kombat 1 en el Fold y ajustar el perfil.
- Portar de Cherry Native:
  - builds 1.0.0 de Galaxy 1 y 1.0.0 y 1.3.1 de Galaxy 2;
  - división del render pass para los Galaxy en Adreno;
  - videos sin imagen que salgan negros;
  - nitidez a 1:1;
  - tope de prewarm a 2.5 GB.
- Kits remotos: la URL sale de la versión 1.x ("kits-1.0") y esa versión no existe en Peanuts.
