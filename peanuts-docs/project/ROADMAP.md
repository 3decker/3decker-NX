# 3decker-NX: estado y roadmap

Escrito el 2026-12-20, después de publicar la 1.5.5; puesto al día el 2026-12-23 (1.7.0 pública, 1.7.1 en trabajo).

Meta del dueño: **no gastar dinero y mantener buena calidad**. Si algo de pago fuera mucho mejor, se usa primero su alternativa gratis.

## 1. Dónde estamos

- **Versión pública:** 1.7.0 (2026-12-22), en 3 APK: normal, Legacy y Mali. En trabajo: 1.7.1.
  - Consolas: Switch 1 (304 juegos con perfil), Switch 2 (35, solo en la APK normal), GameCube/Wii, Wii U, 3DS y, desde la 1.7.0, Game Boy (también Color y Advance), Nintendo DS y Nintendo 64 (primera versión de prueba). N64 y SNES también vía NSO.
  - Descargas al 2026-12-23: 560 de la 1.7.0 en su primer día; 706 de la 1.6.0, la que más tuvo. El repositorio público tiene 32 estrellas.
- **Comunidad:**
  - 473 issues en 3decker-NX-reports (reportes, preguntas, ideas y pedidos): 217 «funciona», 132 cierres, 33 de rendimiento, 25 de gráficos y 23 de preparación. 423 siguen abiertos.
  - Ningún issue abierto en el repositorio de la app.
- **Calidad:**
  - Las pruebas de Python y Java corren en esta PC. Unas 25 no pasan en Windows porque compilan código C que necesita Linux o Android; no dicen nada de la app.
  - `release.ps1` comprueba antes de publicar:
    - los textos y sus traducciones;
    - las notas;
    - el historial de cada juego y la lista de juegos compatibles;
    - la firma;
    - que estén todos los motores, también los de Game Boy, DS y N64;
    - las partidas, lo que manda un reporte y el actualizador (desde la 1.7.1).
  - Lo que falta es probar en teléfonos que no sean el Fold: Mali, gama baja, Android 10–12.
- **Costos actuales: $0.**
  - GitHub: repositorios y releases gratis. Actions apagado para este fork desde el 2026-12-20; las pruebas corren en esta PC.
  - Cloudflare Worker: unas 150 peticiones al día, frente a 100,000 gratis al día.
  - Claude: la suscripción que ya existe. Los agentes gastan cuota de uso, no dinero extra.

## 2. Reglas para no gastar

1. **Nada de GitHub Actions para este fork.**
   - Las pruebas corren en la PC (`release.ps1`).
   - El repositorio público solo mantiene los workflows heredados de Peanuts, que son gratis por ser público.
   - El presupuesto de Actions está en $0.
2. **Cloudflare:** quedarse en el plan gratis. Si KV llegara al límite diario de escrituras (1,000), bajar los límites por IP antes de pagar.
   - Cada reporte o pregunta gasta 2 escrituras y cada pedido de juego hasta 4. Con unos 100 envíos al día son 200–400.
   - Los topes de hoy (300 al día por cada tipo de envío) permiten pasar de 1,000: conviene un tope común.
3. **Agentes:**
   - 1–3 agentes a la vez, solo para trabajo independiente.
   - Juntar sus cambios y subir **una vez** al terminar.
   - Lo que yo puedo hacer en pocos pasos no se delega.
4. **Pruebas en el teléfono:** el Fold del dueño y la app de prueba (`dev.threedecker.nx.test`).
   - No se pagan granjas de dispositivos.
   - Para Mali y gama baja, la alternativa gratis es pedir pruebas a quienes reportan: la etiqueta «necesita-info» y la sección «Por probar».

## 3. Equipo de agentes: evaluación

Hay 8 agentes y 7 skills en `.claude/`, creados con `CLAUDE_AGENT_UPGRADE.md` el 2026-12-19. En la práctica, el trabajo de la auditoría lo hicieron agentes generales con su propia copia de trabajo, guiados por un buen encargo. Los especialistas casi no se usaron.

**Propuesta: pasar de 8 a 4 agentes.** Menos archivos que mantener, sin perder alcance. **Hecho el 2026-12-20** (commit «Agents: 8 to 4…»); el 2026-12-21 se revisaron los 3 skills nuevos contra el repositorio (rutas de i18n y del changelog, etiquetas de 3decker-NX-reports, idioma de quien reporta, `--routes`, `adb exec-out`).

| Se queda | Absorbe | Por qué |
|---|---|---|
| `android-launcher-specialist` | `emulator-port-specialist`, `python-tooling-specialist` | La mayoría de los cambios tocan Java, Gradle, los AAR de los motores y los scripts de empaquetado a la vez. |
| `native-runtime-specialist` | `vulkan-shader-pipeline-specialist` (análisis) | Los cierres nativos y los shaders se investigan juntos; el skill `shader-chain-change` sigue protegiendo la cadena. |
| `game-profile-compatibility-specialist` | — | Es el trabajo más frecuente: perfiles, reportes e historial por juego. |
| `independent-code-reviewer` | `qa-validation-specialist` | Una sola revisión independiente: corre las pruebas y lee el diff. |

**Skills que se quedan:**
- `game-profile-change`
- `native-crash-triage`
- `shader-chain-change`
- `release-readiness`
- `performance-investigation`

**Cambios a los skills:**
- `project-audit` y `coordinate-task` se juntan en uno (`coordinate-task`).
- **Nuevos:**
  - `report-triage`: reporte de la comunidad → reproducir → arreglar → fragmento en `changes/next/` → responder.
  - `phone-test`: las reglas del teléfono (comprobar que no está en uso, el paquete de prueba, no enviar nada) y los pasos de prueba con adb.
  - `translation-update`: filas es/pt, `check_untranslated.py` y los términos fijos.

## 4. Roadmap

### Paso 0: orden (esta semana, sin riesgo)

- [x] Quitar el pipeline nuevo (`3decker-ci.yml`). `peanuts.yml` vuelve a correr solo en `main`. Las pruebas que hacía corren en `release.ps1`.
- [ ] `CLAUDE_AGENT_UPGRADE.md` (en la raíz, fuera de git): ya se cumplió; guardarlo fuera del repositorio o borrarlo.
- [x] Borrar las 34 copias de trabajo de agentes ya juntadas (`.claude/worktrees/agent-*`).
- [x] Borrar los APK viejos de `android/app/out`, que ocupan 8.6 GB. Se guardan los de la última versión pública.
- [x] Juntar el equipo de agentes como en la sección 3 (2026-12-20: 4 agentes; skills nuevos `report-triage`, `phone-test`, `translation-update`).
- [x] Agrupar los reportes: `tools/reports/group_crashes.py` lee los dos lugares (3decker-NX-reports y los issues de 3decker-NX).
- [x] Prueba de humo en el teléfono: `tools/smoke/smoke.py` (juega cada juego listo, fps, captura, compara con la prueba anterior).

### Paso 1: calidad de lo publicado (1.7.1)

1. **Cierres de la 1.7.0.** Primero los más reportados: Zelda BotW (puntero malo) y los juegos de 32 bits que se quedan sin memoria (Luigi's Mansion 2 HD, Pikmin 3 Deluxe).
2. **Partidas a salvo** (hecho, falta probarlo en el teléfono): copia automática de las partidas de Game Boy, DS y N64, y ningún cierre al doblar el teléfono durante un respaldo.
3. **Preparar e importar:** los fallos de preparación que llegan en los reportes.
4. **Responder** los reportes y preguntas abiertos; pedir registros con «necesita-info».
5. **Probar en el Fold** lo que salió «en prueba» en la 1.7.0 y la 1.7.1, y pasar cada entrada del historial a «arreglado» cuando se compruebe.
6. Los textos que siguen en inglés (50 según `check_untranslated.py`), sobre todo los que ve quien juega.
7. Idea para más adelante: sesiones de pistas de rendimiento (ADPF) con la duración real de cada fotograma, solo si una medición en juego muestra tirones o calor de sobra (en el Fold6 el reloj ya baja solo).

### Paso 2: menos trabajo por versión

1. [x] `release.ps1` llama a `history.py release X.Y.Z` (con la fecha del changelog) y a `build`, y se detiene para el commit: ya no se hace a mano.
2. Las notas cortas (`<es-419>`, `<pt-BR>`, `<en-US>`) se generan desde el changelog.
3. [x] La página de compatibilidad muestra también el historial de cada juego (`history.json`), gratis en el mismo Worker.
4. Historial por juego para GameCube/Wii, Wii U y 3DS.

### Paso 3: crecer sin pagar

1. Más juegos, priorizados por los reportes y por «Pedir este juego» (cuenta cuántas personas piden cada uno), no por suposición.
2. [x] «Reportar» desde la pausa en GameCube, Wii, Wii U y 3DS (1.5.8), Game Boy y DS (1.7.0) y Nintendo 64 (1.7.1).
   - Falta: una pantalla para volver a una copia anterior de una partida de Game Boy, DS o N64.
3. Pruebas en otros teléfonos: una lista de voluntarios por gama (baja, media, alta) y Mali, avisada en las notas.
4. Ayuda en español, portugués e inglés con el chat de ayuda que ya existe; no hace falta un servicio de pago.
5. **Difusión (a cargo de Claude, gratis):** un foro en GitHub Discussions; publicaciones de cada versión y mejora en Reddit, Discord, grupos de Facebook, clips cortos y Bluesky/X; un reporte semanal (descargas, estrellas, reportes). Tú creas las cuentas e inicias sesión en Chrome; cada texto se publica con tu «sí». Nunca se mencionan ROMs, keys ni de dónde sacar juegos.

### Fuera del plan

Esto cuesta dinero, y la versión gratis alcanza:
- runners de CI pagados;
- granjas de dispositivos;
- servidores propios;
- Cloudflare de pago.
