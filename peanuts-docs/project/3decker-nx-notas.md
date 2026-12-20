## Qué distingue a 3decker-NX de Peanuts Native

3decker-NX es un fork privado de Peanuts Native (igawa6, davdxpx y colaboradores), basado en su `main` del 2026-12-15 (versión 0.2.2.1, commit `b208b0cc`). Esta lista recoge todo lo que 3decker-NX tiene y Peanuts no. Estado al 2026-12-16; repo privado `3decker/3decker-NX-dev`, rama `3decker-nx`.

### 1. Identidad de la app

- **App propia:** se llama 3decker-NX y su paquete es `dev.threedecker.nx`, así que se instala junto a Peanuts sin reemplazarlo. Tiene su propia llave de firma y versiones propias desde 1.0.0.
- **Créditos:** el README, NOTICE y la página About dan crédito a Peanuts Native, Banana Native, nxnative y Cherry Native (skoghostz).
- **Actualizaciones:** la app busca actualizaciones en el repo de 3decker. Por ahora no hay releases públicas.
- **Semillas de prewarm:** la release genera sus propias semillas de precalentamiento de shaders, porque las privadas de Peanuts no están disponibles.

### 2. Pantalla y generación de cuadros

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

### 3. Juegos guest Vulkan (los que dibujan con su propio Vulkan)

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

### 4. Juegos agregados o mejorados

| Juego | ID | Qué se hizo |
|---|---|---|
| Kingdom Hearts Re:Chain of Memories | `010090C022978002` | Perfil nuevo |
| Kingdom Hearts Birth by Sleep Final Mix | `010090C022978004` | Perfil nuevo |
| MARVEL Cosmic Invasion | `010059D020C26000` | Perfil nuevo (guest Vulkan, provisional) y pausa de LSFG en videos |
| Mortal Kombat 1 | `01006560184E6000` | Perfil nuevo: 27,925 shaders separados en la PC; probado en un Galaxy Z Fold 6 |
| Princess Peach Showtime! | `01007A3009184000` | Perfil nuevo, provisional (Unreal Engine 4): 56,594 shaders separados en la PC; desde la 1.3.2 ya no se cierra (alineación de 64 KB del heap de Unreal); probado en un Galaxy Z Fold 6 |
| Yoshi and the Mysterious Book (Switch 2) | `0400245021D2C000` | Perfil de Cherry Native, más dos arreglos de gráficos (17 atributos y colocación de storage buffers). En pausa: faltan personajes |
| Super Mario Galaxy | `010099C022B96000` | Funciona con guest Vulkan (arreglos de la sección 3) y está en la lista de juegos |
| Super Mario Galaxy 2 | `0100FD8022DAA000` | Igual que Galaxy 1 |
| Devil May Cry 3 Special Edition | `01007B600D5BC000` | Agregado a la lista de juegos de la app (el perfil ya existía, como en Cherry Native) |
| Power Rangers: Rita's Rewind | `0100CAC01C2E4000` | Soporte para el update 1.0.4 (v262144) |
| Mario Kart 8 Deluxe | `0100152000022000` | Filas de la versión 4.0.1 y forma de imagen |
| Paper Mario: TTYD, Super Mario RPG, Mario & Luigi: Brothership | | Forma de imagen por juego para el Fold |
