# Plantilla de notas de versión

Las notas son para quien juega: qué cambió, en qué juego, consola o teléfono, y qué hacer. El porqué técnico va en el commit, no en las notas.

La misma estructura sirve para la sección del changelog de la app (`android/app/src/main/assets/3decker-nx/changelog-versions.md`) y para el texto de la release de GitHub. `tools/release/lint_notes.py` revisa las dos; `release.ps1` lo ejecuta antes de publicar y se detiene si encuentra un FAIL.

## Nota completa (español, idioma principal)

```markdown
## X.Y.Z (AAAA-MM-DD)

**Resumen:** <lo más importante de esta versión, en una o dos frases; 500 caracteres o menos>.

### Nuevo
- **<Función>** (<dónde: Ajustes › …>): <qué puedes hacer ahora>. <Consolas: Switch 1 / Switch 2 / GameCube / Wii / Wii U / 3DS>.

### Mejoras por juego
- **<Juego>** (<consola>, versión <x.y.z>): <qué cambió para ti>. <Qué hacer: «Prepáralo de nuevo» / nada>. <Reporte #N, si vino de la comunidad>.

### Arreglos
- <Qué fallaba> → <cómo va ahora>. <Consolas o teléfonos afectados>.

### Teléfonos
- **Gama baja:** <qué cambia>.
- **Gama media:** <…>.
- **Gama alta:** <…>.
- **Versión Mali / Legacy:** <solo si hay algo propio>.

### Qué hacer al actualizar
- <Pasos concretos, o «Nada: tus juegos y partidas se mantienen».>

### Por probar
Estos cambios todavía no se han probado en un teléfono. Si juegas alguno, cuéntanos cómo va con **Reportar este juego**:
- <lista corta de juegos o funciones>

### Problemas conocidos
- <Problema>: <solución temporal>.
```

Deja fuera las secciones vacías, salvo **Resumen**, que va siempre.

### Português (Brasil)

`**Resumo:**` · `Novidades` · `Melhorias por jogo` · `Correções` · `Celulares` (entrada / intermediário / topo de linha) · `O que fazer ao atualizar` · `Para testar` · `Problemas conhecidos`.

### English

`**Summary:**` · `New` · `Game-by-game improvements` · `Fixes` · `Phones` (entry-level / mid-range / high-end) · `What to do after updating` · `Needs testing` · `Known issues`.

## Resumen corto (Google Play, primer párrafo de GitHub, aviso de actualización)

500 caracteres o menos **por idioma** (el límite de Google Play). `lint_notes.py` da FAIL si la línea **Resumen:** o un bloque `<es-419>`, `<pt-BR>` o `<en-US>` pasa de 500.

```
<es-419>
• <Lo nuevo más importante>
• <Juego o consola mejorado>
• <Arreglo principal>
• Gama baja: <…>
Detalles y juegos por probar: Ajustes › App › Changelog.
</es-419>
<pt-BR>
…
</pt-BR>
<en-US>
…
</en-US>
```

En GitHub, el resumen de los tres idiomas va arriba y la nota completa de cada idioma dentro de `<details><summary>Español</summary> … </details>`. Los bloques «Which file», «You need» y «Credits» de cada release se cambian por un enlace al README: «¿Qué APK instalo? · Créditos y licencias».

## Gamas de teléfono

Habla de gama, no de modelo. Si el modelo de GPU ayuda, ponlo una sola vez entre paréntesis: «gama alta (Adreno 830)».

- **Gama baja:** los teléfonos en los que el Modo ligero de la app se activa solo (`LightMode.classify` en `android/app/src/main/java/dev/nxnative/android/LightMode.java`):
  - Adreno 5xx y 610 a 639 (por ejemplo, Snapdragon 662, 680, 685, 7xx de primera época, 845).
  - Mali-G31, G51, G52, G57, G71, G72, G76 y las Mali-T (por ejemplo, Helio G99, Dimensity 6xxx).
  - PowerVR de líneas anteriores (Rogue, SGX, BXM/BXE).
  - Cualquier teléfono con 4 GB de RAM o menos.
- **Gama media:** Adreno 640 a 735, Mali-G77, G78, G610, G710 o similares, con 6 a 8 GB de RAM.
- **Gama alta:** Adreno 740 o superior (Snapdragon 8 Gen 2 en adelante), Immortalis, Xclipse recientes, con 12 GB de RAM o más.

Palabras que no se usan para teléfonos: viejo, antiguo, débil, potente, low-end, budget, flagship. En inglés se usa entry-level / mid-range / high-end.

## Cómo escribir

- **Segunda persona:** «tu teléfono», «tus partidas», «prepáralo de nuevo».
- **Lenguaje neutral:**
  - «la comunidad», «quien juega», «otras personas con tu GPU», en vez de «los jugadores».
  - «el equipo de 3decker-NX», en vez de «el desarrollador».
  - «Jugador 1» se queda cuando es el nombre del puesto del mando.
- **Nada de «simplemente», «fácil» ni «obviamente»:** di el paso concreto.
- **Consolas por su nombre:** Switch 1, Switch 2, GameCube, Wii, Wii U, 3DS. Nunca por el emulador ni por la app de la que viene un arreglo.
- **Fuera de las notas:**
  - Nombres de otras apps o proyectos.
  - Interruptores internos (`DM_…`, `NX_…`, `AW_…`).
  - Hashes de commit, nombres de archivos de código y bloques de `código`.
  - Jerga del motor (formatos de textura, búferes, hilos, «pase de dibujo»…).
- **Créditos:** los créditos y avisos de licencia se quedan, porque las licencias los exigen, pero van en Acerca de, `NOTICE`, `android/NOTICE.md` y la sección Créditos del README. Nunca en las notas de versión.
- **Botones:** escríbelos tal como salen en la app en ese idioma («Reportar este juego», no «Report this game»).
- **Por probar:** se dice una vez, en su sección, no al final de cada línea.
- **Reportes:** cita el número cuando un arreglo vino de un reporte (#61). Así quien lo reportó ve que se escuchó.
- **Tamaño:** la nota completa, idealmente en menos de 4000 caracteres. El detalle de cada juego va en la página del juego.

## Lista de comprobación antes de publicar

1. ¿Tiene **Resumen**, y el resumen corto tiene 500 caracteres o menos por idioma?
2. ¿Cada entrada dice qué cambia para quien juega, dónde está y qué hacer?
3. ¿Se nombran las consolas en vez de emuladores o apps, y la gama en vez del modelo de chip (salvo entre paréntesis)?
4. ¿`python -I tools/release/lint_notes.py --version X.Y.Z` da 0 FAIL? Revisa también sus WARN.
5. ¿«Por probar» aparece una sola vez? ¿«Problemas conocidos» está al día?
6. ¿Están los tres idiomas (es, pt-BR, en), con los botones tal como salen en la app en cada idioma?
7. ¿El lenguaje es neutral (segunda persona, «la comunidad», «el equipo»), sin «simplemente», «fácil», «débil» ni «viejo»?
8. ¿Están los números de reporte de los arreglos que vinieron de la comunidad?
9. ¿Los créditos nuevos están en Acerca de, `NOTICE` y el README, y no en la nota?
10. ¿Está la versión en `docs/whats-new.tsv` (es, en, pt) y sus pruebas en `tools/compat/team_tested.md`? De ahí salen la portada de GitHub, la página de descarga y la lista de compatibilidad (`tools/release/README.md`).
11. ¿Terminan las notas de GitHub con la lista completa de los juegos que se añaden? Se hace con `python -I tools/release/added_games.py write <archivo de notas> --version X.Y.Z`, después del último commit. Sin ella, la versión no se publica.
