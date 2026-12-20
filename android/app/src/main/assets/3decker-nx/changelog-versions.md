# Changelog de 3decker-NX

## 1.5.5 (sin publicar)

- El menú de pausa y el indicador de rendimiento ya salen en español y portugués («Hoy 18:41», «Jugando desde hace…», «Batería», «Energía», «Reloj de CPU»…). El reporte del menú de pausa tiene su icono.
- Con el Fold abierto, el engranaje de Ajustes ya no queda fuera de la barra de arriba: con varias consolas se usa el botón «Consolas», como con el teléfono cerrado.
- **Juegos de Switch 2, reportes:** el aviso de cierre de un juego de Switch 2 tiene ahora el botón «Enviar reporte», que abre el mismo formulario que en Switch 1 (qué pasó, «¿Funciona en otra app?», el registro de esa partida adjunto y limpio) con el juego, su versión, «Switch 2», el driver y la causa del cierre ya puestos, y lo envía sin cuenta de GitHub. Antes solo estaba «Compartir registro», que abre el menú de compartir de Android con los archivos (sigue ahí). La página de cada juego de Switch 2 tiene también «Reportar este juego». Sin probar todavía en un teléfono.
- **Juegos de Switch 2, driver Turnip:** en teléfonos Adreno (como el Galaxy Z Fold6), si el Turnip de la app de Switch 2 ya estaba instalado, una actualización que no lo trae ya no lo borra ni deja los juegos en el driver del sistema (con el de Qualcomm, Mario Kart World se cerraba al compilar shaders): ese Turnip sigue siendo el predeterminado y el recomendado. Sin probar todavía en un teléfono.
- **Reportar sin salir del juego (Switch 1 y Switch 2):** el menú de pausa del juego tiene ahora «Enviar reporte»: pausa el juego y abre el mismo formulario de la página del juego (qué pasó, la valoración y lo que se enviará) con el juego, su versión, el driver, la GPU y el registro de esta partida ya puestos. Al cerrarlo el juego sigue en pausa; se continúa tocando la pantalla o con A. GameCube/Wii, Wii U y 3DS aún no lo tienen. Sin probar todavía en un teléfono.
- **Asignación de botones, diseños rápidos:** el editor de Asignación de botones (para todos los juegos y la de cada juego) tiene ahora tres botones para poner A, B, X e Y de una vez: Switch (B/A, Y/X), Xbox (A/B, X/Y) y Xbox A/B. Los demás botones no cambian y ningún botón de Switch queda repetido. Tomado de BananaNative (MIT), sin probar todavía en un teléfono.
- **Mandos integrados de AYN (Thor, Odin 2, Odin 2 Portal, Odin 2 Mini, Odin 3):** el mando del propio aparato se reconoce también en los Odin (antes solo en el Thor) y, mientras el estilo de mando del sistema no sea Xbox, sus botones van por la letra impresa: el botón A de la derecha es la A de Switch (antes el mando sin configurar cambiaba A por B y X por Y). Solo afecta a un mando que aún no tenga configuración guardada o al usar «Restablecer». Idea tomada de BananaNative (MIT), sin probar todavía en un aparato AYN.
- **Nuevos juegos de Switch 2, sin probar todavía:** Super Mario Odyssey – Nintendo Switch 2 Edition, Red Dead Redemption: Nintendo Switch 2 Edition, Overcooked! 2 – Nintendo Switch 2 Edition y Super Mario Party Jamboree – Nintendo Switch 2 Edition + Jamboree TV. Sus perfiles y shaders vienen de BananaNative (MIT); ninguno se ha probado aún en 3decker-NX. Además, la app de Switch 2 informa al juego de todos los núcleos que permite (Red Dead Redemption se quedaba en negro sin eso), y Mario Kart 8 Deluxe de Switch 2 queda preparado para más adelante (aún sin activar).
- **Super Mario 3D All-Stars** (actualización 1.1.4): el menú, Super Mario 64 y Super Mario Sunshine ya no salen como «Aún no compatible»: se pueden preparar. Para los dos juegos, que dibujan con Vulkan, la app ahora corrige lo que los drivers del teléfono no aceptan: texturas R4G4 (las de Super Mario 64), formatos de vértice escalados (Sunshine en el driver de Qualcomm), consultas fuera de su rango y una barrera grabada después de cerrar un búfer de comandos. El menú tampoco debería cerrarse al arrancar: la fuente de iconos de la app dibuja ahora un círculo para los iconos que le faltaban (el menú pide uno sin comprobarlo). Perfiles y correcciones tomados de BananaNative, sin probar todavía en un teléfono.
- **Información en pantalla (Switch 1), consumo:** con el teléfono enchufado ya no muestra vatios falsos (en un Galaxy Z Fold6 al 100 % salían de +1 W a +35 W en la misma pantalla); ahora dice «Cargando» o «Conectado». Con batería, la lectura detecta mejor las unidades del teléfono y descarta valores absurdos; la página de estadísticas de la segunda pantalla y el resumen de la partida siguen la misma regla. Sin probar todavía en un teléfono.
- **Más textos en español y portugués:** el aviso cuando un juego se cierra (qué pasó, qué hacer y la página «Qué significa», para todos los tipos de cierre), el valor de Reloj de la GPU con Ahorro activado, la línea del Overlay («11 de 11 elementos») y el estado de la preparación de los juegos de Switch 2 («En pausa: por ti…»). Sin probar todavía en un teléfono.
- **Switch 2, más textos en español y portugués:** el aviso cuando un juego se cierra ya no mezcla inglés: «Causa probable» y la página «Qué significa» salen traducidas (también para Switch 1, que en esa línea seguía en inglés). También el estado de la revisión de shaders en la tarjeta del juego, los avisos de imagen incompleta, la página Avanzado, varias opciones de Ajustes y las ventanas de la app de Switch 2 con textos fijos en inglés. Sin probar todavía en un teléfono.
- **Informes:** el registro que va con un informe ya no se llena de líneas repetidas: un bloque que se repite (por ejemplo, los mandos que el juego desconecta una y otra vez) se envía una sola vez con «se repite N veces más», y así caben las líneas útiles. Las líneas de cierre y [RED] se envían siempre.
- **Juegos de Switch 2:** la información en pantalla muestra ahora el uso de la GPU y de la CPU en porcentaje (por ejemplo «GPU 47% 18.2 ms» y «CPU 23%»), como en Switch 1; el de la GPU solo en teléfonos con GPU Adreno. Sin probar todavía en un teléfono.
- **Juegos de Switch 2, Reloj de la GPU en «Automático»:** en los Snapdragon 8 Gen 2 y 8 Gen 3 con Turnip, la GPU ya no va siempre al máximo: sube el reloj solo cuando el juego lo necesita, como en Switch 1 (allí, en un Galaxy Z Fold6, NSMBU Deluxe bajó a 231 MHz a 60 fps y unos 5 °C menos). «Siempre al máximo» sigue igual. Sin probar todavía en un teléfono.
- **Copia de tus partidas antes de cada actualización:** al tocar Instalar en la página de actualización, la app copia primero las partidas de Switch, Switch 2, GameCube y Wii y Wii U a un .zip en su carpeta (backups), y guarda las 3 más recientes; si pasan de 2 GB avisa y no las copia. En Ajustes, Biblioteca, Partidas de todos los juegos, «Copias de partidas antes de actualizar» las lista y permite guardar una copia en otro lugar. Idea tomada de BananaNative. Sin probar todavía en un teléfono.
- **Super Nintendo – Nintendo Switch Online** (actualización 6.0.0) ya no se cierra al empezar un juego de la lista (Result 0xe15): el juego pide el servicio de eventos de misiones (mnpp:app), que la app ahora le da sin conexión. Sin probar todavía en un teléfono.
- **Nintendo 64 – Nintendo Switch Online** (actualización 4.2.0) ya no sale como «Aún no compatible»: se puede preparar. El emulador de N64 del juego traduce el código de cada juego mientras corre (JIT), y la app ahora le da ese servicio. Perfil tomado de seedds/nxnative, sin probar todavía en un teléfono.
- **El nombre de la app ya no sale como «Dolphin Emulator»** en teléfonos en español o portugués (pasaba desde la 1.5.3 en el icono, en Recientes y en Ajustes de Android).
- **Rayman Legends: Definitive Edition** ya no se cierra a los pocos segundos: el juego usa el decodificador de audio Opus de una forma que la app no atendía (reporte #61). Además, la preparación encuentra ahora sus shaders, guardados en los archivos IPK del juego (antes solo encontraba 8 y la pantalla quedaba negra). Hay que prepararlo de nuevo. Sin probar todavía en un teléfono.
- **Diablo II: Resurrected:** la preparación encuentra ahora sus shaders, guardados en el almacenamiento CASC de Blizzard (antes solo encontraba los pocos de su programa y la pantalla quedaba negra). Hay que prepararlo de nuevo. Sin probar todavía en un teléfono.
- **Borrar los datos de la app** cuenta bien las partidas de Switch 2 antes de borrarlas, y su ventana está en español y portugués.
- **Idioma:** si eliges «Predeterminado del sistema» en los ajustes de Switch 2, ya no vuelve al idioma anterior al abrir la app otra vez.
- **Más textos traducidos:** los avisos cortos de la app (unos 120) ya salen en español y portugués.
- **Drivers:** la página principal de drivers también comprueba que el archivo descargado es el que publica GitHub.
- **Versión Mali:** las texturas ya no se vuelven a subir en cada cuadro en juegos como Trails in the Sky (un arreglo que la versión Adreno ya tenía).
- **Versión Mali:** si la pantalla se queda atascada (1 imagen por segundo), la app la rehace sola en vez de seguir así el resto de la partida.
- **Switch 2:** la lectura de archivos grandes ya no falla cuando la memoria del juego se protege a la vez (un arreglo que Switch 1 ya tenía).
- **«Necesitamos más información»:** si la ventana se cerraba sin responder (al girar o plegar el teléfono), vuelve a salir la próxima vez que abras la app.
- **Escala de resolución 1x:** si antes de la 1.5.3 elegiste 1x en Ajustes, el modo ligero ya no la cambia a 0.75x o 0.5x; se mantiene 1x hasta que elijas otra escala o cambies el modo ligero.
- **Modo ligero y PowerVR:** solo las PowerVR antiguas (Rogue, SGX, BXM/BXE) inician más ligeras; las actuales, como la DXT de los Pixel 10, ya no bajan a 0.5x.
- **Mario vs. Donkey Kong:** el juego desconecta una y otra vez los mandos 3 a 8 aunque no haya ninguno; la app ya no avisa al juego de un cambio que no ocurrió ni llena el registro con esas líneas (reporte #65, bajones de fps en cada nivel). Sin probar todavía en ese teléfono.
- **Reportes de cierres:** el registro adjunto lleva también las líneas justo antes del cierre y los avisos en rojo anteriores, que la lista de hilos dejaba fuera (lo pedían los cierres de Zelda: Breath of the Wild en la AYN Odin2 Portal, reportes #70 y #71). Sin probar todavía en ese dispositivo.
- **Nuevo: Ahorro** (Ajustes › Rendimiento e imagen, y en los ajustes de cada juego): deja el reloj de la GPU al teléfono, usa el modo Portátil donde el juego lo permite, activa la protección térmica y quita la generación de fotogramas salvo que la actives para ese juego. Los juegos a 30 fps se quedan en 30 y los de 60 siguen a 60. Sin probar todavía en un teléfono.
- **Nuevo: Reloj de la GPU** (Ajustes › Rendimiento e imagen): Automático (como hasta ahora), Siempre al máximo o Apagado (lo decide el teléfono, más fresco). Con Ahorro queda en Apagado. Sin probar todavía en un teléfono.
- **Juegos de Switch 2:** también siguen el Reloj de la GPU y el Ahorro (de este solo la parte del reloj de la GPU). En Automático los juegos de Switch 2 siguen como hasta ahora. Sin probar todavía en un teléfono.
- **Menos trabajo durante el juego:** con el juego en marcha, la app mira su registro cada 2 segundos en vez de cada segundo y ya no reescribe el registro oculto (eso volvía a dibujar la pantalla del juego y a pasar la traducción por ella); el indicador de temperatura del overlay pregunta cada 2 segundos en vez de cada medio segundo. Sin probar todavía en un teléfono.
- **Immortals Fenyx Rising:** nueva opción «Arreglo de búferes partidos» en los ajustes del juego: copia por partes las texturas de búfer cuya memoria está repartida en varios trozos (antes se quedaban sin usar). Apagada por defecto. Sin probar todavía en un teléfono.
- **No Man's Sky:** nueva opción «Arreglo de texturas comprimidas» en los ajustes del juego: los bloques de textura que el juego comprime en la GPU se copian también a texturas con más niveles de detalle, para texturas turbias o con ruido. Apagada por defecto. Sin probar todavía en un teléfono.
- **Outlast:** nueva opción «Arreglo de texturas negras» en los ajustes del juego: una textura que el juego agranda sigue recibiendo el detalle fino que carga después (antes podía quedarse totalmente negra). Apagada por defecto. Sin probar todavía en un teléfono.
- **Ajustes en la segunda pantalla:** Modo ligero, Protección térmica, Sugerir una mejora, Chat de ayuda y Compatibilidad de juegos ya tienen su explicación.
- **Resident Evil** (sin probar) ya no fuerza dos ajustes antiguos de texturas copiados de The Great Ace Attorney Chronicles: la app ya trata esas texturas en todos los juegos.
- **Immortals Fenyx Rising y Alan Wake Remastered:** dos ajustes que sus perfiles traían de Polar nunca llegaban a la app (gráficos en el hilo del juego contra los cuelgues de Fenyx Rising; sonido que ya no frena las escenas de Alan Wake a 20 fps). Ahora son opciones del juego, activadas por defecto como recomendadas. Sin probar todavía en un teléfono.
- **Driver de Qualcomm (Adreno):** los borrados completos de profundidad se hacen ahora dentro de un pase de dibujo; en Adreno 830 el borrado anterior dejaba una profundidad vieja y la escena podía salir vacía (arreglo tomado de BananaNative). Sin probar todavía en un teléfono.
- **Menos cierres por falta de memoria del driver:** la compilación anticipada de shaders (la que ningún dibujo espera) se pausa cuando el proceso ya usa la mitad de las regiones de memoria que permite Android; el compilador del driver de Qualcomm y Turnip deja regiones que no libera y el juego podía cerrarse (arreglo tomado de BananaNative). Sin probar todavía en un teléfono.
- **Ahorro de RAM con almacenamiento (memoria en archivo):** si mover un bloque de memoria al archivo o de vuelta falla, o falta memoria para la lista de bloques, sus datos ya no se pierden ni se mezclan con los de un bloque nuevo en la misma dirección (arreglo tomado de BananaNative; puede tener que ver con cierres de Zelda: Breath of the Wild en teléfonos de 8 GB). Sin probar todavía en un teléfono.
- **Caché de shaders más segura:** se escribe del todo al almacenamiento antes de reemplazar la anterior, así un apagón o un cierre a mitad ya no la deja vacía o rota (arreglo de Peanuts Native, vía BananaNative). Sin probar todavía en un teléfono.
- **Juegos de Switch 2, gráficos:** dos arreglos de Switch 1 pasan también a Switch 2: con Turnip, las texturas que el juego lee con otro formato (como RGB9E5 o R11G11B10) se crean sin compresión UBWC, para evitar bloques y colores rotos (BananaNative lo arregló así en Ocarina of Time); y con el driver de Qualcomm, los borrados completos de profundidad se hacen dentro de un pase de dibujo para que la escena no salga vacía en Adreno 830 (arreglo tomado de BananaNative). Sin probar todavía en un teléfono.

## 1.5.4 (2026-12-20)

- **«Necesitamos más información»:** si el desarrollador tiene una pregunta sobre un reporte que enviaste, la app te la muestra al abrirla, con un cuadro para responder y el registro del juego. Tu respuesta se añade al reporte. Solo vale para reportes enviados desde esta versión.
- **Reportes más útiles cuando un juego se cierra:** el registro que se adjunta guarda siempre la parte del cierre (dónde y en qué hilo falló), que antes se perdía en juegos grandes como Zelda: Breath of the Wild. Si un reporte es demasiado grande, se envía con un registro más corto en vez de sin registro.
- **«¿Funciona en otra app?»** en los reportes de cierres, gráficos y lentitud: eliges la app (Peanuts, Asterwake, Cherry, Banana, Eden, Citron, Sudachi u otra), su versión y a cuántos fps va allí. Nos ayuda a buscar el arreglo que esa app ya tiene.
- **Borrar los datos de la app** ahora avisa también de las partidas de GameCube, Wii, Wii U y Switch 2, que se borran con todo lo demás.
- **Copias de seguridad:** las claves de Wii U y la sesión de RetroAchievements ya no van a las copias de Android ni al pasar a otro teléfono, y en Android 11 o anterior tampoco las claves y el firmware.
- **Drivers descargados:** se comprueba que el archivo es el mismo que publica GitHub antes de instalarlo.
- **Juegos sin probar:** los 49 juegos de Polar dicen «Probado en Android: Aún no» en vez de «Sí».

## 1.5.3 (2026-12-20)

- **Super Mario Galaxy:** ya no se cierra en los niveles de agua. Los hilos del juego de Wii, que en la Switch se turnan en un solo núcleo, corrían a la vez en el teléfono y uno borraba el puntero de gráficos que otro estaba usando. Ahora se turnan como en la consola. Sin probar todavía en un teléfono: si se sigue cerrando, repórtalo.
- **Modo ligero para teléfonos antiguos** (Ajustes › Gráficos › Velocidad, Automático de inicio): en una GPU por debajo de lo que piden los juegos (Adreno 610 a 630, Mali-G52/G57/G76, PowerVR) o un teléfono de 4 GB, los juegos inician a 0.75x (0.5x en las más débiles), con el ahorro de RAM en teléfonos de 6 GB y la protección térmica activados. Solo cambian los valores de inicio; lo que elijas para un juego sigue mandando. En una Adreno 610, New Super Mario Bros. U Deluxe pasó de 16-24 a 45 fps a 0.5x.
- **49 juegos nuevos de Switch 1 (de Polar, sin probar todavía en esta app):** Alan Wake Remastered, Bloodstained: Curse of the Moon, Bloodstained: Ritual of the Night, Borderlands: Game of the Year Edition, BRAVELY DEFAULT Ⅱ, Cozy Land, Diablo II: Resurrected, Divinity: Original Sin 2 - Definitive Edition, DOOM 3, DRAGON QUEST BUILDERS 2, DRAGON QUEST MONSTERS: The Withered World, Factorio, Farming Simulator 26: Nintendo Switch Edition, Fate/hollow ataraxia REMASTERED, Fate/stay night REMASTERED, FIFA 23 Legacy Edition, FINAL FANTASY VIII Remastered, GOD EATER 3, Guilty Gear Strive, Hellblade: Senua's Sacrifice, Immortals Fenyx Rising, L.A. Noire, LEGO Star Wars: The Skywalker Saga, Little Nightmares III, Live A Live, Mega Man Legacy Collection, Metro 2033 Redux, Minecraft for Nintendo Switch, No Man's Sky, Outlast 2, Outlast: Bundle of Terror, Persona 5 Strikers, Rayman Legends: Definitive Edition, Re:ZERO -Starting Life in Another World- The Prophecy of the Throne, Resident Evil, Sam & Max: The Devil's Playhouse, Sid Meier's Civilization VI, Sid Meier's Civilization VII, Slay the Spire, South Park: The Fractured but Whole, The Legend of Heroes: Trails into Reverie, The Witcher 3: Wild Hunt — Complete Edition, TSUKIHIME A piece of blue glass moon, ULTRA STREET FIGHTER II: The Final Challengers, UnMetal, Unravel Two, Warhammer Survivors, What Remains of Edith Finch y Ys X: Nordics. Persona 5 Strikers, Trails into Reverie, Ys X, Outlast 2, Unravel Two, Naruto Storm 3 y Xenoverse 2 traen parche de 60 fps; Ys X, Outlast 2 y Unravel Two, imagen más ancha en teléfonos anchos; Diablo II se juega sin conexión. Pruébalos y cuéntanos cómo van con **Reportar este juego**.
- **Ya no hay que volver a preparar los juegos al actualizar:** desde la 1.4.5 cada actualización convertía otra vez el código de todos los juegos preparados antes, aunque el resultado era idéntico. Ahora la app reconoce esa versión del convertidor como equivalente.
- **Idioma: Português (Brasil).** En Ajustes › App › Idioma de la app; Automático lo elige en un teléfono en portugués. También los textos que la app arma por partes (revisión de archivos, consejos de driver, contadores, avisos).
- **Compatibilidad de juegos** (Ayuda): una tabla que se arma sola con los reportes de los jugadores: qué juegos funcionan, en qué GPUs y a cuántos FPS.
- **Turnip ya no se cierra al empezar en Android 11** (GitHub #1, Adreno 620): la librería de ganchos del driver exportaba nombres de funciones del sistema, y el cargador de Vulkan de Android 11 saltaba a una de ellas, que era un dato y no código. Ahora quedan ocultos.
- **Zelda: Skyward Sword HD ya no se cierra en Mali** (reportes #16, #17, #19 y #20, Mali-G57): el motor leía los datos de un shader que el juego ya había liberado; ahora lo detecta y sigue.
- **GameCube y Wii (Dolphin) y 3DS (Azahar) en español y portugués:** el idioma de la app ahora es también el idioma de Android para la app (Android 13 o más), así que las pantallas de Azahar, que ya traían español y portugués, lo siguen, y las de Dolphin vienen traducidas por nosotros. Switch 2 ya los tenía. Wii U (Cemu) también viene traducido: elige el idioma en sus Ajustes › Generales › Idioma.
- **Sugerir una mejora** (Ajustes › Ayuda): pide una opción nueva, un cambio o un arreglo, sin cuenta; le llega al desarrollador. Y **Chat de ayuda**: respuestas a las preguntas comunes, con forma de preguntarle al desarrollador.
- **Buscar** encuentra los juegos de Switch 2 por su ID de título (los que empiezan por 04), no solo los de Switch 1.
- **Inicio en español y portugués:** las pestañas Todos, Compilando, Listo, Falta compilar y Aún no compatible ya no salen en inglés.

## 1.5.2 (2026-12-20)

- **Controles:** un botón en pantalla puede quedar pulsado, repetir solo (turbo) o hacer una macro; el stick derecho se puede invertir (en controles y en pantalla); el botón Atrás de un control (por ejemplo Logitech F310) se puede asignar; y en Ajustes del juego › Controles, «Invertir movimiento» por eje del giroscopio y del acelerómetro. El giroscopio del teléfono sigue funcionando después de una suspensión larga, y amiibo tiene «Poner el siguiente del ciclo» (de Peanuts). Nueva opción «Menos controles durante los videos» (apagada de inicio): mientras el juego muestra un video, solo quedan A, B, + y −; toca junto a ellos para verlos todos.
- **Quitar juego** puede borrar también los archivos del juego, cada uno marcado por separado (de Peanuts), y avisa si tus partidas están dentro de la app (desinstalarla las borra), con un botón para respaldarlas.
- **Protección térmica** (apagada de inicio, en Ajustes › Gráficos y en la pestaña Rendimiento del juego): cuando el teléfono se calienta baja la escala de resolución un paso cada 30 segundos mientras siga caliente, nunca por debajo de 0.5x, y la vuelve a subir al enfriarse.
- **Aviso de versión sin probar:** «No volver a mostrar para este juego». Y si un juego sin perfil es de otra región, el aviso dice qué ID de título y versión espera el perfil.
- **Reportes:** si no se pueden enviar, se pueden guardar en Descargas.
- **Arreglos por juego (de Peanuts, sin probar todavía en un teléfono):** Pokémon Legends: Arceus a 60 fps (lanzamientos, combates, escenas, diálogos y menús con su ritmo normal); Super Mario Bros. Wonder (los diálogos ya no se quedan parados a 90/120 fps); Pokémon Espada (el Dinamax termina en las incursiones a 60 fps; hay que volver a preparar el juego); Leyendas Pokémon: Z-A (salir de escaleras y aterrizar a 40–45 fps); Tears of the Kingdom (vuelven la lluvia y el humo); Ōkami HD (la escena inicial se dibuja con el driver de Qualcomm); EA SPORTS FC 27 (dos sombreados corregidos; hay que volver a preparar el juego).
- **DRAGON BALL Sparking! ZERO:** nueva opción «Arreglo de cámara lenta», recomendada y activada, que en las pruebas de otros jugadores mantuvo los 60 fps.
- **Nuevas versiones:** Trails in the Sky 2nd Chapter 1.0.5, Octopath Traveler 0 1.0.6, Super Mario 3D World 1.1.0 y Village in the Shade 1.0.0.
- **Generación de cuadros integrada (ZeroFG) en la versión Adreno:** funciona sin Lossless.dll. En Ajustes de generación de cuadros, Motor: Automático (Lossless Scaling si hay Lossless.dll, si no la integrada), Integrada o Lossless Scaling, y se puede cambiar durante el juego.
- **Generación de cuadros:** los juegos Vulkan piden 120 Hz aunque Android tenga la pantalla en 60 Hz (antes, a 60 fps x2, no generaba cuadros); los cuadros generados ya no se pierden tras un cuadro tardío, y se mantienen con resolución dinámica (de Peanuts).
- **Juegos nuevos (de Peanuts, sin probar todavía en esta app):** Pikmin 3 Deluxe, Luigi's Mansion 2 HD, Marvel Ultimate Alliance 3, Bayonetta Origins, LIVE A LIVE, Tales of Vesperia Definitive Edition, Ys VIII, Shin Megami Tensei V: Vengeance (Asia), Life is Strange Remastered, Nine Sols, Shantae: Half-Genie Hero, Resident Evil 0, Destroy All Humans!, Disney Dreamlight Valley, LEGO Bricktales, Alien: Isolation, SD Gundam Battle Alliance, The War of Genesis, Planet of Lana II, Lollipop Chainsaw RePOP, Tales from the Borderlands, Salt and Sanctuary, Circuit Superstars y Shin chan: Me and the Professor on Summer Vacation.
- **Persona 5 Tactica:** perfil nuevo de Peanuts; las batallas a 60 fps iban al doble de velocidad, ahora el juego va a sus 30 fps.
- **Juegos de 32 bits:** más memoria por debajo de 4 GB (Luigi's Mansion 2 HD la necesita).
- **Motor, para todos los juegos (de Peanuts, sin probar todavía en un teléfono):** menos caídas de fps en sesiones largas; la preparación de shaders se detiene si falta memoria en vez de cerrar el juego; más de 32 texturas por llamada, formatos de vértice 10-10-10-2 y videos sobre texturas que la GPU borró; Dragon Quest XI S ya no se cierra al iniciar por los registros de programa.
- **Guardado más seguro:** un error al leer la carpeta de guardado ya no termina un guardado a medias ni borra archivos, y el aviso de «no se pudo guardar» sale en más casos.
- **Drivers de GPU:** dos fuentes nuevas para descargar Turnip (Alliance-Sky para Peanuts y seph1709 para Adreno 6xx); nuevo ajuste por juego «Modo de dibujo de Turnip» (sysmem, gmem, nobin, noubwc, nolrz), visible solo con un driver Turnip; el aviso de volver al driver del teléfono sale tras dos cierres seguidos al iniciar, y una sola vez si eliges conservar el driver; y manteniendo pulsado el ícono de la app, «Elegir driver de GPU».
- **Switch 2 (de Cherry Native, sin probar):** se aceptan los .nup con compresión LZ4 (codec 2) de otros empaquetadores; los juegos Unreal (Yoshi, Orbitals) usan memoria alineada a 64 KB como en Switch 1; y arreglos de arranque para The Witcher 3, Animal Crossing, Mario Party Jamboree y Hogwarts Legacy.
- **Adreno 610 a 639 (Snapdragon 680 y parecidos):** el driver recomendado es ahora un Turnip 27.0 (como Mr. Purple T31). El EOL-24.3.4 que recomendábamos solo da Vulkan 1.0 en estas GPU y los juegos no inician (gracias por el reporte).

## 1.5.1 (2026-12-19)

- **Borrar carpetas de guardado:** cuando un juego (de Switch 1 o Switch 2) intenta borrar una carpeta que todavía tiene archivos, recibe la respuesta de la consola (carpeta no vacía) y no un error desconocido, así puede borrarla por completo. Corrección tomada de Lichii.
- **Correcciones de Switch 2 tomadas de Lichii (sin probar en un teléfono):** Kirby Air Riders ya no debería congelarse en el menú al cambiar los vídeos de muestra; Pokémon Pokopia recibe el nombre escrito completo en UTF-8 (no solo la primera letra); Orbitals ordena la memoria compartida de sus partículas para que la aurora se vea bien. Los arreglos del agua de Splatoon Raiders y de la música por encima de 60 fps de Ocarina of Time no aplican todavía aquí.
- **Navidad y Año Nuevo:** del 1 de diciembre al 6 de enero cae nieve en Home y cuelgan luces bajo la barra de arriba; del 31 de diciembre al 2 de enero hay fuegos artificiales cada vez que abres la app y, el 31, una tarjeta con la cuenta regresiva al año nuevo (se cierra con Ocultar). El logo de la app lleva gorro de Santa y nieve en Navidad, y fuegos, gorro de fiesta y el año en Año Nuevo; el ícono del teléfono también cambia (se puede apagar). Nada de esto se ve durante un juego, y todo queda quieto con Reducir movimiento o el ahorro de batería. Ajustes › App › Apariencia › Decoración de temporada: Automática, Siempre activa o Apagada.

## 1.5.0 (2026-12-19)

- **Escala de resolución durante el juego:** el panel del juego (Rendimiento) tiene Escala de resolución para todos los juegos de Switch 1, el mismo ajuste de Ajustes del juego. Se aplica al instante, sin reiniciar, como en Switch 2: el juego rehace su imagen al nuevo tamaño en uno o dos fotogramas, y queda guardado para ese juego. Funciona así en todos los teléfonos, también en la versión Mali (Exynos y otros Mali). También hay Reiniciar el juego en General y bajo el driver gráfico.
- **Escalado a la pantalla en todos los juegos:** como en Switch 2, el panel deja elegir cómo se escala la imagen a la pantalla (SGSR 1, FSR 1, bilineal o vecino más cercano), al instante. Las opciones de cada juego muestran también qué hacen.
- **30 fps estables:** DRAGON BALL: Sparking! ZERO 2.0.76 ofrece un límite de 30 fps para teléfonos que no llegan a 60, y tras una partida lenta la app ofrece una vez pasar ese juego a 30 fps.
- **Configuración guiada con driver:** el asistente del primer inicio tiene un quinto paso, el driver gráfico recomendado para tu teléfono, y al terminar explica dónde está cada consola y qué quiere decir Falta compilar.
- **Recorrido de Home:** la primera vez, unas burbujas señalan tus juegos, Compilar todo, Consolas, Ajustes y el menú del juego. Se puede ver otra vez en Ajustes › Ayuda.
- **Archivos de cada consola:** en Ajustes › Ayuda, qué archivos acepta cada consola y cómo se instala un .cia de 3DS.
- **Revisar mis juegos:** en Ajustes › Ayuda, revisa los archivos de juego de tus carpetas y avisa de los que no van a funcionar: un .cia con una parte cifrada (necesita las claves de tu propia 3DS), un juego de Nintendo DS (.nds, no corre aquí), o un archivo dañado. El botón + de Todas las consolas avisa lo mismo.
- **3DS con lo mejor de AzaharPlus:** con el aes_keys.txt de tu propia 3DS en la carpeta sysdata de Azahar, los juegos cifrados funcionan y un .cia cifrado se instala. Un .cia en tu carpeta de juegos aparece en la lista y se juega sin instalarlo. Trucos incluidos para cientos de juegos (Menú del juego › Cheats). La app no trae ninguna clave.
- **El 3DS dice por qué no instala:** si un .cia no se instala, sale un aviso en pantalla con la razón, no solo en las notificaciones.
- **Tiempo de compilación por juego:** las portadas con Falta compilar dicen cuánto tarda más o menos ("unos 5 a 9 min"), aprendido de las compilaciones de tu propio teléfono.
- **Aviso de guardado:** si un juego no puede guardar (por ejemplo, el teléfono está lleno), sale un aviso en el juego; tu último guardado se conserva.
- **El aviso "¿Cómo corrió?" ya tiene sus botones:** al cerrar un juego después de jugar, el aviso para reportar mostraba solo el texto y no dejaba elegir. Ahora salen Reportar, Tuvo problemas, Ahora no y No volver a preguntar. Lo mismo en el fondo del editor de controles.
- **Actualización rápida:** después de actualizar la app, un juego ya compilado que necesita rehacer algo dice Actualización rápida con el tiempo que tarda, y solo rehace lo que cambió. Jugar ahora sigue disponible.
- **Sobre este juego:** la página de cada juego dice para qué versión está hecho el perfil, qué versión tienes, si ya se probó en Android y el driver recomendado. Antes de compilar avisa si tu versión no es la del perfil o si el perfil no está probado en Android.
- **Menú rápido en el juego:** en Rendimiento, el overlay de rendimiento, la resolución y el driver de GPU (el driver se aplica la próxima vez que abras el juego).
- **Guardados de todos los juegos:** en Ajustes › Biblioteca › Guardados, dónde están, exportarlos todos a un .zip, e importar los de otro emulador (carpetas de Eden, yuzu, Citron o Sudachi). Antes de importar se hace una copia de tu guardado.
- **Mods:** un .7z o .rar dice que no se puede instalar (usa un .zip).
- **Controles:** en Mandos, cualquier mando puede pasar a ser el jugador 1.
- **Juego al azar:** en Ordenar, abre un juego listo al azar.
- **Home recuerda dónde estabas** al volver de Ajustes.
- **Agregar juego explica qué hay en la carpeta:** si eliges una carpeta sin un juego que se pueda agregar, la app dice qué encontró (vacía, archivos comprimidos que hay que descomprimir, juegos de otra consola, NSP o XCI que lee la Biblioteca) y qué hacer, en vez de "no main.npdm". El aviso de Home sin juegos sale en español.
- **Arreglos de Peanuts:** el juego ya no se queda trabado si falla un envío a la GPU, hilos más estables, texturas que no leen fuera de su memoria, mods en la tarjeta SD que no se sobrescriben, un empaquetador más seguro, y una compilación ya no retoma la que otra app dejó a medias.

## 1.4.9 (2026-12-19)

- **Primeros pasos en Home:** una tarjeta con lo que un juego necesita antes de arrancar (las claves de tu consola, acceso a todos los archivos, una carpeta de juegos y el driver recomendado para tu teléfono), cada uno con ✅ o un botón para hacerlo. Desaparece cuando todo está listo, o con Ocultar.
- **¿Funciona mi juego?:** en Ajustes › Ayuda, busca por nombre o código los juegos que tienen perfil (Switch 1 y Switch 2) antes de descargar nada. Si no está, te deja pedirlo.
- **Pedir un juego, ya relleno:** el botón Pedir un juego abre GitHub con el nombre y el código del juego ya puestos.
- **Jugar sin mods después de un cierre:** si un juego con mods se cierra solo, el aviso ofrece iniciarlo una vez sin mods (tus mods se quedan instalados). Un mod hecho para otra versión del juego es una causa común.
- **Ahorro de RAM después de un cierre por memoria:** si Android cierra el juego por falta de memoria, el aviso ofrece activar el ahorro de RAM para ese juego.
- **Driver recomendado al jugar:** si elegiste para un juego un driver distinto al que su perfil recomienda en tu teléfono, la app te lo dice una vez y te deja cambiarlo.

## 1.4.8 (2026-12-19)

- **La app reconoce la consola del juego:** al agregar un juego, la app lee su código (01… es de Switch 1, 04… es de Switch 2) antes de copiar o descifrar nada. Si lo agregas en la consola equivocada te lo dice y lo pasa a la correcta con un toque (Agregar en Switch 1 / Agregar en Switch 2).
- **Aviso de juego sin perfil:** si un juego de Switch 1 todavía no tiene perfil en 3decker-NX, te lo dice enseguida, con un botón para pedirlo (Ajustes › Ayuda › Pedir un juego). Un juego de Switch 2 que no está en la lista probada avisa antes de importarlo.
- **Agregar juego en Todas las consolas:** la página Todas las consolas tiene su botón +. Eliges el archivo de cualquier consola y la app lo manda a la suya: Switch 1, Switch 2, GameCube y Wii, Wii U o 3DS.
- **NSP y XCI de Switch 1:** si eliges un NSP cifrado o un XCI de Switch 1 en Agregar juego, la app ofrece agregar su carpeta a la Biblioteca, que es donde se leen (con las prod.keys de tu consola).
- **Más claro en qué consola estás:** Home dice Switch 1 junto a la versión, el menú Consolas dice "ahora en Switch 1", y la parte de Switch 2 pide juegos de Switch 2 y explica dónde van los de Switch 1.

## 1.4.7 (2026-12-19)

- **Reportes más privados:** el log que se adjunta a un reporte ya no deja ver nombres de carpetas con espacios (por ejemplo la carpeta donde guardas tus juegos o un mod). Antes una ruta con espacios podía pasar a medias.
- **Juegos de Switch 1 en la sección de Switch 2:** si agregas un juego de Switch 1 de 32 bits en Consolas › Switch 2, ahora te dice que lo agregues en Consolas › Switch 1 (antes decía "The Android host requires AArch64").

## 1.4.6 (2026-12-19)

- **Descargas de mods con velocidad:** mientras baja un mod de GameBanana se ve el porcentaje, la velocidad y el tiempo que falta (por ejemplo "40% · 1.2 MB/s · faltan unos 2 min").
- **Versiones con nombre en los trucos:** cuando no hay trucos para tu versión, la lista de versiones que sí los tienen ya no muestra códigos como "06861592": muestra el número de actualización (v1376256), en orden, y cuenta las que no tienen nombre ("y 5 compilaciones más").

## 1.4.5 (2026-12-19)

- **18 juegos nuevos de Switch 1** (perfiles de Banana Native que trae Cherry Native 1.2.0, sin probar aquí todavía): Metroid Prime 4: Beyond, Apollo Justice: Ace Attorney Trilogy, Bloodstained: Curse of the Moon 2, Cytus α, Persona 5 Tactica, Super Nintendo Entertainment System – Nintendo Classics, The Rogue Prince of Persia, Sonic Superstars, It Takes Two, South Park: The Stick of Truth (a 60 fps), The Binding of Isaac: Rebirth, Kirby's Dream Buffet, Final Fantasy V y VI, Mario Golf: Super Rush, Twelve Minutes, Romance of the Three Kingdoms XIV: Diplomacy and Strategy Expansion Pack y Overcooked! All You Can Eat.
- **Descargar trucos:** en Mods y trucos › Añadir, Descargar trucos busca en las bases de datos de la comunidad (nx-cheats-db y switch-cheats-db) los trucos de la versión exacta de tu juego. Si solo hay para otra versión, te dice para cuáles.
- **Descargar mods:** Descargar mods busca en GameBanana los mods de tu juego, con búsqueda por nombre; se descargan y se instalan como un zip que eligieras tú. Los que vienen en 7z o RAR se abren en su página.
- **Carpetas que antes no se podían elegir:** una carpeta de mods o trucos de la que el teléfono no da la ruta (una app de archivos del fabricante, o sin acceso a todos los archivos) ahora se copia primero y se instala igual.
- **Archivos .nup con LZ4:** se leen los .nup de otros empaquetadores (codec 2, LZ4, y el índice al final del archivo).
- **"¿Cómo te fue?" antes:** la pregunta para reportar al volver de un juego sale ahora después de 2 minutos de juego (antes 5).

## 1.4.4 (2026-12-19)

- **Reportes con log:** al enviar un reporte de un cierre, un error gráfico o lentitud, la casilla **Adjuntar el log del juego** (marcada) manda también las primeras y últimas líneas del log, limpias: sin nombres de archivo, carpetas, llaves ni identificadores. Sale como comentario plegado en el reporte, para que se pueda ver qué falló.

## 1.4.3 (2026-12-19)

- **Juegos de Switch de 32 bits:** algunos juegos de Switch son programas de 32 bits y hasta ahora no corrían. 3decker-NX trae el traductor de Peanuts Native (por Kyss007) que, al preparar el juego, pasa su código a 64 bits una sola vez. Los juegos de 32 y de 64 bits corren en la misma app; cada uno en su modo, sin que elijas nada.
- **New Super Mario Bros. U Deluxe:** perfil nuevo (actualización 1.0.2). Probado en un Galaxy Z Fold 6 con Turnip: a 60 fps, y se prepara en el teléfono en unos 5 minutos.
- **Probado que no cambia nada en los de 64 bits:** Super Mario Odyssey, Mario Kart 8 Deluxe y Super Mario Galaxy 2 siguen a 60 fps. Un arreglo hace que Odyssey se siga preparando igual que antes.

## 1.4.2 (2026-12-19)

- **Copias automáticas de partidas:** después de cada sesión, si la partida cambió, se copia sola en la carpeta save-backups (verificada, como Copiar partidas). Se guardan las 5 últimas automáticas; tus copias propias nunca se tocan. Una app de sincronización (Syncthing o una de carpetas en la nube) puede llevarla fuera del teléfono. Se apaga en Ajustes › Biblioteca, y la pestaña Partidas dice cuándo fue la última.
- **Compartir ajustes:** en la tarjeta Recomendado de cada juego, Compartir mis ajustes envía un código (3DNX1.…) y Importar ajustes pega el de otro jugador. Solo lleva ajustes de rendimiento, nunca el driver, los controles ni los trucos.
- **Lo que le funciona a otros:** cuando dos o más jugadores con tu misma GPU reportan con 4 o 5 estrellas que un juego funciona bien con los mismos ajustes, la tarjeta lo muestra ("Le funciona bien a N jugadores con tu Adreno 750") con Usar estos ajustes.
- **Limpieza de cachés:** al abrir un juego se borran solas las cachés de shaders de un driver que no usas hace 45 días, y las de versiones viejas.
- **Logros (RetroAchievements):** Ajustes › Ayuda › Logros abre la página de Dolphin para activarlos en GameCube y Wii e iniciar sesión con tu cuenta; dice si tienes sesión iniciada.
- **Consejos para Samsung:** una vez después de tu primer juego (y en Ajustes › Ayuda): añadir la app a Game Launcher, el rendimiento de Game Booster y Pausar carga USB PD.
- **Arreglos:** las copias automáticas esperan a que el juego suelte la partida; abrir Ajustes ya no cierra la app; se importan actualizaciones cuyo parche no trae tabla de subsecciones (antes salían como dañadas, por ejemplo New Super Mario Bros. U Deluxe 1.0.2; ese juego es de 32 bits y todavía no corre en 3decker-NX).

## 1.4.1 (2026-12-18)

- **Enviar reporte sin cuenta:** al enviar un reporte ahora eliges **Enviar** (sale directo desde la app, sin cuenta de GitHub, y te da el número del reporte) o **Abrir GitHub** (con tu cuenta, como antes). Hay un cuadro opcional para contar qué pasó. Si no se puede enviar, la app ofrece GitHub.
- **Aviso de actualización:** la ventana ya no se cierra al tocar fuera ni con Atrás, solo con Actualizar o Más tarde. En el Galaxy Fold ya no desaparece al abrir el teléfono.
- **Volver al juego:** si sales a la pantalla principal con un juego abierto, la tarjeta Continuar dice "Sigue abierto" y el botón "Volver al juego" te regresa donde estabas, sin volver a cargarlo.
- **Archivos no mostrados:** si en tus carpetas hay archivos de juego que la app no muestra, arriba sale "N archivos no mostrados"; al tocarlo ves cada archivo y por qué (no se pudo leer, es una actualización o DLC sin su juego base, o está comprimido).
- **Modo Batería del teléfono:** si eliges Batería en el panel de juegos del teléfono (Game Booster en Samsung), el juego va a 30 fps donde se puede, más fresco y con más batería.
- **Aviso de calor antes:** el aviso usa ahora el pronóstico de temperatura de Android, así llega antes de que el teléfono se ponga lento. En un Samsung cargando, sugiere "Pausar carga USB PD" de Game Booster.
- **Cambio de driver:** si abres un juego con un driver distinto al de la última vez, un aviso explica que los primeros minutos pueden dar tirones mientras se preparan los shaders.
- **Cierres con Turnip:** si un juego se cierra después de 10 minutos o más con Turnip, el aviso sugiere probar el driver del sistema.
- **Driver recomendado:** la tarjeta dice cuándo se revisó la recomendación (12/2026).
- **Arreglos:** etiqueta "App distinta" en la lista de jugadores, licencia de Azahar (GPL-3.0 o posterior) y textos de ayuda de Idioma de la app y Pedir un juego.

## 1.4.0 (2026-12-18)

- **Rendimiento en la página de cada juego:** una tarjeta nueva junta todo lo que hace que un juego vaya mejor:
  - **Batería / Equilibrado / Rendimiento:** un solo toque cambia el límite de fps y la resolución dinámica juntos (solo los que tiene el juego). Equilibrado vuelve a lo recomendado o a lo de siempre.
  - **La última vez:** cómo funcionó tu última partida (fps de media, en los momentos más lentos, bajones y si el teléfono se calentó), con un consejo que le corresponde.
  - **Comparar drivers:** juegas unos 3 minutos con cada uno de dos drivers, en la misma zona, y la tarjeta te muestra los dos resultados y cuál fue más fluido, con un botón para quedarte con cualquiera.
  - **¿Cómo te funcionó? Repórtalo:** envía un reporte en tres toques (qué pasó, estrellas, y ves todo lo que se envía antes de abrir GitHub).
- **Después de jugar 5 minutos o más,** al volver a la pantalla principal la app pregunta una vez cómo te funcionó, con Ahora no y No volver a preguntar.
- **Aviso de calor:** si el teléfono se calienta durante un minuto de juego, un aviso abajo ofrece bajar a 30 fps con un toque.
- **Aviso de memoria:** antes de abrir un juego que necesita mucha memoria, si queda poca libre, la app te dice cuánta hay y que cierres otras apps, o juegas igual.
- **Ajustes explicados:** debajo de los ajustes principales (resolución, upscaler, límite de fps, resolución dinámica, driver y otros) una línea dice qué ganas y qué pierdes.
- **Enviar reporte:** desde la página del juego, después de jugar o cuando un juego se cierra solo, eliges qué pasó (se cerró, no compiló, se ve mal, va lento o funciona bien) y le das estrellas. La app llena sola el juego, el teléfono, la GPU, el driver, los ajustes y cómo funcionó tu última partida, y en un crash la causa que encontró. Antes de enviar ves cada línea: no incluye nombres de archivos, carpetas ni cuentas. Los reportes llegan, por categoría, a [3decker-NX-reports](https://github.com/3decker/3decker-NX-reports), y cada lunes un resumen junta los crashes que se repiten, los juegos peor calificados y qué driver va mejor en cada GPU, para mejorar los ajustes recomendados.
- **Aviso de actualización:** si hay una versión nueva, al abrir la app sale una ventana con Actualizar y Más tarde (antes salía solo una vez y luego quedaba solo el icono de arriba).
- **Pantalla de afuera del Fold:** el nombre y la versión ya no se parten letra por letra junto a los botones de arriba; si no caben, queda solo el logo (la versión está en Ajustes › App).
- **Español:** la ventana de Reportar, los cuadros de la página del juego (Controles, Acompañante, Ayuda, Avanzado) y "min jugados" en Continuar ya salen en español. Las ventanas se ven más sólidas, sin que se lea la página de atrás.

## 1.3.9 (2026-12-18)

- **Driver recomendado para tu teléfono:** Ajustes › Driver de GPU muestra arriba el driver recomendado para la GPU de tu teléfono, por qué, qué tan seguro es (confianza alta, media o baja) y una segunda opción. Si ya lo tienes instalado, un toque lo pone; si no, abre la fuente correcta para descargarlo. Adreno 6xx y 7xx: Turnip (la versión según la GPU); Adreno 8xx: el driver del sistema, con Turnip Gen8 como segunda opción por juego; Mali, Immortalis, Xclipse y PowerVR: el driver del sistema. Viene de una investigación de los drivers que usa la comunidad en diciembre de 2026.
- **Ajustes recomendados por juego:** la página de cada juego muestra arriba "Recomendado para tu <GPU>" con los ajustes que mejor le van a ese juego en tu GPU, si están en uso, y un botón "Usar lo recomendado" si cambiaste alguno. Si el juego pide un driver que no tienes (por ejemplo Turnip), lo dice y abre Driver de GPU. Solo se recomienda lo que está medido y anotado para ese juego; si no hay nada para tu GPU, lo dice. Nueve juegos nuevos recomiendan Turnip en los drivers de Qualcomm donde se midieron fallos: Mario Tennis Aces, Hyrule Warriors DE, Ōkami HD, Crash Bandicoot 4, Monster Hunter Rise, Octopath Traveler II, Crisis Core, DOOM Eternal y Dragon Quest I & II HD-2D.
- **Abrir en Todas las consolas mostraba solo algunos juegos:** con "Abrir la app aquí" encendido, al abrir la app no salían los juegos de Switch 1, porque la página se abría antes de que Home leyera la biblioteca. Ahora espera esa lista y los agrega con sus portadas en uno o dos segundos.

## 1.3.8 (2026-12-18)

- **App en español:** nueva opción en Ajustes › App › Idioma de la app (Automático, English, Español). Automático sigue el idioma del teléfono. Casi toda la app se muestra en español: Home, Ajustes, la página de cada juego, compilaciones, controles, amiibo, partidas, los avisos y las pruebas. Los nombres de juegos, drivers y archivos no cambian, y algún texto raro todavía puede salir en inglés.
- **Aviso cuando un driver de GPU no funciona:** si un juego, la prueba de preparación o la autoprueba se cierran mientras cargan un driver propio (como Turnip), al volver la app lo dice y ofrece usar el driver del propio teléfono (System), para ese juego o como predeterminado. Solo avisa si Android dice que fue un cierre por error, no cuando tú detienes la app.
- **Todas las consolas en una página, con portadas:** Consolas › Todas las consolas muestra en una cuadrícula, como Home, tus juegos de Switch, Switch 2, GameCube/Wii, Wii U y 3DS, cada uno con su portada y una etiqueta de su consola. Arriba hay filtros por consola, y la página se acomoda al Fold abierto o cerrado. Tocar un juego lo abre (un juego de Switch sin compilar abre su página; mantener presionado un juego de Switch abre su página). Las portadas de GameCube, Wii, Wii U y 3DS vienen de GameTDB, la misma base de datos que usa Dolphin; solo se envía el código del juego, y se puede apagar en la misma página. Sin internet, o apagado, se usa el ícono del propio juego (3DS, Wii U) o su inicial.
- **Todas las consolas, más útil:** buscar por nombre; ordenar por jugados hace poco o A–Z; favoritos (mantén presionado un juego) con su propio filtro; y el tiempo de juego debajo de cada juego (Switch y Switch 2 como antes; GameCube, Wii, Wii U y 3DS cuentan desde ahora el tiempo en pantalla de los juegos abiertos desde 3decker-NX). Los paquetes .wuhb de Wii U muestran su ícono y su nombre.
- **Abrir en Todas las consolas:** en Ajustes › App, o en la misma página, el ícono de la app puede abrir Todas las consolas en vez de Home. Viene apagado.
- **Fechas en el idioma de la app:** "jugado por última vez" y las demás fechas salen en español aunque el teléfono esté en inglés.
- **Aviso de formatos para Switch y Switch 2:** la primera vez que tocas Agregar juego, o que abres Switch 2, una pantalla corta explica qué archivos sirven (.nsp, .nsz, .xci, .xcz, .nup o carpeta de dump) y que un .nup ya debe traer la actualización que pide el juego; si no, hay que usar el NSP o XCI base junto con el NSP de la actualización, o Importar de nuevo.
- **Presentación de cada consola:** la primera vez que abres GC / Wii, Wii U o 3DS, una pantalla corta explica qué archivos lee, que tienen que ser tus propios dumps y dónde está el botón para agregar tu carpeta de juegos.
- **Turnip en Android 12 o menos (Legacy):** en un Realme X50 5G (Adreno 620, Android 11) todos los juegos se cerraban al empezar con Turnip, también la prueba de preparación (GitHub #1). Las librerías con las que se carga un driver propio (libadrenotools) se leían desde dentro del APK, algo que Android 11 no hace bien. Ahora, por debajo de Android 13, la app las copia una vez a su carpeta privada y las carga desde ahí. En Android 13 o más no cambia nada. Probado en un Galaxy Z Fold 6 con la copia activada a la fuerza: Turnip carga y la prueba de preparación termina; en Android 11 falta confirmarlo.
- **Mensaje claro cuando el .nup no tiene la actualización:** si un juego ya preparado como .nup se hizo sin su actualización, la compilación se detenía con "versión no probada" y pedía hacer un dump de esa versión, aunque la actualización estuviera en tus carpetas (caso real: Super Mario Galaxy 1.0.0 en el .nup, actualización 1.3.1 al lado). Ahora el mensaje explica que la actualización no está dentro del .nup y que Importar de nuevo, en Más opciones de la página del juego, lo vuelve a hacer con la actualización.

## 1.3.7 (2026-12-18)

- **Nintendo 3DS dentro de la app:** el botón **3DS** abre Azahar (2127.1.1, el sucesor de Citra) dentro de 3decker-NX. La primera vez te pide una carpeta para sus datos (crea una nueva, por ejemplo `Azahar`). Agregas la carpeta de tus juegos con el botón **+** (**Add games folder** la primera vez), o instalas un `.cia` desde **••• › Install CIA**. Probado en un Galaxy Z Fold 6 con Checkpoint (un programa casero libre): se instala, arranca y muestra las dos pantallas con los controles táctiles, con la APK estándar y la Legacy.
- Los juegos tienen que ser copias tuyas, sacadas de tu propia consola o cartucho (por ejemplo con GodMode9). La app no trae juegos, claves ni archivos de sistema de Nintendo, y no explica cómo conseguirlos.
- En las tres APKs: estándar, Legacy y Mali (Azahar necesita Android 10, como Legacy y Mali). En GPUs Mali no se ha probado todavía. Azahar guarda sus datos en la carpeta que eliges y no toca los de un Azahar instalado por separado. Se actualiza con 3decker-NX: no te pide descargar Azahar aparte.
- **Botón Consoles:** en pantallas angostas, 3DS va junto a Switch 2, GC / Wii y Wii U en el botón **Consoles**.
- **About** nombra a Azahar (GPL-3.0) entre lo que trae la app.
- **¿Qué APK instalo?** Igual que en la 1.3.4, ahora con 3DS en las tres:
  - **Estándar** (`3decker-nx-1.3.7.apk`): Snapdragon con Android 12 o más. Trae Switch 1, Switch 2, GameCube / Wii, Wii U y 3DS.
  - **Legacy** (`3decker-nx-legacy-1.3.7.apk`): Snapdragon con Android 10, 11 o 12, o un Snapdragon viejo. Trae Switch 1, GameCube / Wii, Wii U (desde Android 11) y 3DS.
  - **Mali** (`3decker-nx-mali-1.3.7.apk`): GPU Mali o Immortalis (MediaTek, Google Tensor, Exynos viejos). Trae Switch 1, GameCube / Wii, Wii U (desde Android 11) y 3DS.

## 1.3.6 (2026-12-18)

- **Portadas en la biblioteca de Switch 2:** un juego cuya copia no trae ícono, y que el servicio de portadas de internet no conoce, mostraba solo una letra (Super Mario Bros. Wonder - Nintendo Switch 2 Edition). Ahora la app busca la portada en este orden:
  1. El ícono de la propia copia (en una Switch 2 Edition, el del juego de Switch 1 que viene en la misma copia).
  2. El servicio de portadas de internet.
  3. En una Switch 2 Edition, la portada del mismo juego de Switch 1 en ese servicio (Wonder, Kirby and the Forgotten Land).
- Si un juego sigue sin portada, mantén presionada su tarjeta y elige **Set cover image** para poner una imagen tuya.

## 1.3.5 (2026-12-18)

- **Pedir un juego:** en **Settings › Help › Request a game** (y en **About**) se abre en GitHub un formulario para pedir un juego (Discussions › Ideas): nombre, consola (Switch 1, Switch 2, GameCube, Wii o Wii U), versión, región y detalles. Los pedidos de juegos van ahí, no en **Report this game**, que es para juegos que ya tienes.
- **About** nombra a Dolphin (GameCube y Wii) y a Cemu (Wii U) entre lo que trae la app.

## 1.3.4 (2026-12-18)

- **Reportar este juego:** en la página de cada juego, **More › Report this game** abre en GitHub el formulario ya llenado con tu teléfono, su chip, la RAM, la versión de Android, el driver y los ajustes de ese juego. Eliges **It works** (lo que te funcionó, para que otros con el mismo teléfono lo copien) o **A problem** (un error; adjunta allí el log con **Share log…**). La app no envía nada sola: tú revisas y envías el formulario.
- **Tabla de compatibilidad:** los reportes de "It works on my device" se juntan solos en una tabla por juego, con el teléfono, el driver y los ajustes: [COMPATIBILITY.md](https://github.com/3decker/3decker-NX/blob/compatibility/COMPATIBILITY.md).
- **GameCube y Wii dentro de la app:** el botón **GC / Wii** abre Dolphin (2609b) dentro de 3decker-NX. Agregas la carpeta de tus juegos (`.iso`, `.rvz`, `.wbfs`…) con **Add Games**. Probado en un Galaxy Z Fold 6 con Mario Kart Wii: arranca y guarda.
- **Wii U dentro de la app:** el botón **Wii U** abre Cemu (0.5, el port para Android) dentro de 3decker-NX. Toca **+** arriba (o **Add games folder** en el centro la primera vez) y elige la carpeta de tus juegos; ya no hace falta ir a los ajustes de Cemu. Los juegos descifrados (carpetas `code`, `content`, `meta`, o `.wua`) no necesitan claves. Probado en un Galaxy Z Fold 6 con Mario Party 10: llega al menú principal, también con la APK Legacy (60 fps).
- **Botón Consoles:** en pantallas angostas (el Fold cerrado), Switch 2, GC / Wii y Wii U van juntos en un solo botón **Consoles**; con la pantalla abierta cada consola tiene su botón.
- En las tres APKs: estándar, Legacy y Mali. Wii U necesita Android 11 o más: en Android 10, Legacy y Mali no muestran Wii U. En GPUs Mali, Cemu rinde bastante menos que en Adreno. Dolphin y Cemu guardan sus datos aparte, en las carpetas `dolphin` y `cemu` de la app, y no tocan los de un Dolphin o Cemu instalado por separado.
- **¿Qué APK instalo?**
  - **Estándar** (`3decker-nx-1.3.4.apk`): Snapdragon con Android 12 o más (los juegos de Switch piden Android 13). Trae Switch 1, Switch 2, GameCube / Wii y Wii U.
  - **Legacy** (`3decker-nx-legacy-1.3.4.apk`): Snapdragon con Android 10, 11 o 12, o un Snapdragon viejo con Vulkan 1.1 o 1.2. Trae Switch 1, GameCube / Wii y Wii U (Wii U desde Android 11).
  - **Mali** (`3decker-nx-mali-1.3.4.apk`): GPU Mali o Immortalis (MediaTek Dimensity y Helio, Google Tensor, Exynos viejos). Trae Switch 1, GameCube / Wii y Wii U (desde Android 11; en Mali va bastante más lento).
  - **¿Por qué Legacy y Mali no traen Switch 2?** El motor de Switch 2 necesita Android 12 o más, las funciones más nuevas de Vulkan, drivers de Snapdragon (Adreno) y un teléfono muy potente. Los teléfonos para los que existen Legacy y Mali no lo pueden correr; si el tuyo puede, te toca la estándar.
  - Para cambiar de tipo, instala la otra APK encima: tus juegos y partidas se quedan.

## 1.3.3 (2026-12-17)

- **Importar partidas de Peanuts Native es más fácil:** si en **Import save** eliges la carpeta de copias de **Back up saves** (`save-backups`), ahora sale la lista de copias con fecha y hora, la más reciente arriba. Antes se importaba la carpeta entera y el juego no encontraba la partida. Probado en un Galaxy Z Fold 6 con Paper Mario: The Thousand-Year Door.
- **Un paquete de juego ya no se importa como partida:** si eliges un `peanuts-pack-….zip` en **Import save**, la app avisa que es el juego preparado y que va en **Import pack…**.
- **Tutorial, sección 8:** cómo traer tus partidas de Peanuts Native u otro emulador.

## 1.3.2 (2026-12-17)

- **Princess Peach Showtime! ya no se cierra:** se cerraba a los pocos segundos de empezar. Su administrador de memoria (rpmalloc) espera bloques alineados a 64 KB, como en la Switch; ahora los juegos Unreal reciben así los bloques de 64 KB exactos. Probado en un Galaxy Z Fold 6, junto con Mortal Kombat 1.

## 1.3.1 (2026-12-17)

- **Botón + para agregar juegos en Switch 1:** un botón redondo abajo a la derecha de la pantalla principal, como en Switch 2. Agrega un juego que no está en tu carpeta de juegos: una carpeta de dump o un archivo `.nup`/`.nsp`.
- **Los juegos de Switch 2 ya no salen en la lista de Switch 1:** Kirby and the Forgotten Land NS2 (y cualquier juego de Switch 2 en tu carpeta) salía con "No support" y su número en lugar del nombre. Ahora solo aparece en la sección Switch 2, donde se juega.
- **La etiqueta de Switch 2 dice la versión de la app:** en el juego y en la pantalla de Switch 2 ahora dice "3decker-NX 1.3.1 · Switch 2", en lugar de "3decker-NX Switch 2 0.1 · … · unofficial build". El registro del juego sigue guardando también la versión interna de Asterwake.
- **Tutorial con fotos:** las 10 capturas tomadas en un Galaxy Z Fold 6.
- **Princess Peach Showtime! tiene perfil (provisional):** ya no sale como "No support". Es Unreal Engine 4, como Mortal Kombat 1; sus 56,594 shaders se separaron en la PC. En esta versión se cierra a los pocos segundos: lo arregla la 1.3.2.

## 1.3.0 (2026-12-17)

- **Nueva APK Mali para teléfonos con GPU Arm Mali o Immortalis** (`3decker-nx-mali-1.3.0.apk`: MediaTek Dimensity, Samsung Exynos, Google Tensor), con el motor de Switch 1 de MaliPeanutGPT tal como lo trae Cherry Native Mali:
  - Solo juegos de Switch 1. No trae Switch 2 ni frame generation.
  - Corre desde Android 10 y Vulkan 1.1.
  - Si el driver no tiene placed memory maps, el motor usa su modo de copia en lugar de quedar en pantalla negra.
  - Usa ajustes de memoria más bajos y los ajustes por juego que Cherry Native Mali midió (EA SPORTS FC 27, Zelda: Breath of the Wild, Stray, Demon Slayer 2, Hogwarts Legacy).
  - Entre las descargas de drivers aparecen primero los drivers PanVK para Mali.
  - Se actualiza sola, pero solo a Mali.
  - Trae los arreglos de 3decker-NX para juegos con Vulkan propio (Super Mario Galaxy 1 y 2, Hades, Kingdom Hearts): caché de pipelines, pantalla derecha, arreglos de shaders.
  - Trae **Zoom para llenar** la pantalla y el estirado por juego.
  - **No probada en un teléfono con Mali todavía.**
- **Aviso claro para archivos .nup dañados:** si el índice de un .nup está roto (como pasó con Kirby), la app ya no dice que el dump está incompleto. Ahora dice que el archivo está dañado y que hay que volver a copiarlo.
- **La APK Legacy trae un driver Turnip incluido** (Mesa Turnip 27.0.0-R2, de StevenMXZ). Los drivers de fábrica de los Adreno viejos no tienen placed memory maps y los juegos se quedan en negro; con este, la Legacy puede dibujar sin descargar nada. Se instala solo como driver elegible: el del sistema sigue siendo el predeterminado, y se elige en Ajustes › GPU driver. **No probado en un teléfono con Android 10–12 todavía.**
- **Herramienta de PC para preparar juegos** (`tools/pc-prep` en el repositorio): prepara un juego en una PC con Windows usando las mismas herramientas de tu APK y lo pasa al teléfono. Kirby NS2 tarda unos 17 minutos en vez de unas 3 horas. **No probada en un teléfono todavía.**
- **Tutorial en español** (`docs/tutorial` en el repositorio): de instalar la app a jugar juegos de Switch 1 y Switch 2, y cómo usar la herramienta de PC.
- Créditos: MaliPeanutGPT (MIT), Cherry Native de skoghostz (GPL-3.0), los shaders BCn de Granite de Hans-Kristian Arntzen (MIT), el decodificador ASTC de BOTWRecompAndroid (MIT) y bc_decoder (MPL-2.0).

## 1.2.0 (2026-12-17)

- **Nueva APK Legacy para Android 10, 11 y 12** (`3decker-nx-legacy-1.2.0.apk`), con la idea y los arreglos de Cherry Native Legacy:
  - Corre juegos de Switch 1 en GPUs con Vulkan 1.1 o 1.2, tomando de las extensiones lo que Vulkan 1.3 trae de serie.
  - Usa ajustes de memoria para teléfonos de 4 a 6 GB.
  - No trae Switch 2 ni frame generation.
  - Se actualiza sola, pero solo a Legacy.
  - En la Legacy, la revisión del teléfono pide Android 10 y Vulkan 1.1, y lee de sus extensiones las funciones de Vulkan 1.2/1.3 que el motor usa.
  - **No probada en un teléfono con Android 10 todavía.**
- **Mario Kart World 1.9.0 sin "Unsupported version" al preparar:** Prepare reconoce la 1.9.0 por el código del juego (como ya hacía al jugar desde 1.1.5). Su preparación usa las mismas comprobaciones de shaders que antes con Try anyway, sin pedirlo.
- **La app funciona en Android 10 y 11:** cada función de Android 11/12 tiene su versión para Android 10. Por ejemplo, el permiso de almacenamiento se pide con el diálogo del sistema. En Android 12 o más nuevo nada cambia.

## 1.1.9 (2026-12-17)

- **Preparar juegos de Switch 1 más rápido:** igual que en Switch 2, la búsqueda de shaders lee el principio de cada archivo del juego una sola vez, con varios hilos, en lugar de cinco veces, una por cada tipo de archivo comprimido. Los shaders encontrados son los mismos. Se nota más en juegos con muchos archivos.

## 1.1.8 (2026-12-17)

- **Preparar Mario Kart World 1.9.0 mucho más rápido:** la búsqueda de shaders lee solo los 106 archivos que los tienen, en lugar de los 206 mil del juego. El resultado se compara con la lista de 1.9.0 guardada en la app, y si no coincide hace la búsqueda completa como antes. En la PC ese paso bajó de 2 minutos a 7 segundos; en el teléfono deberían ser un par de minutos en lugar de ~38.

## 1.1.7 (2026-12-17, publicada dentro de 1.1.8)

- **Preparar juegos de Switch 2 más rápido:** antes de buscar shaders, la app revisaba los archivos del juego cuatro veces, una por cada tipo de archivo comprimido. Ahora lee el principio de cada archivo una sola vez, con varios hilos. En Mario Kart World (206 mil archivos) ese paso tarda la mitad en la PC; en el teléfono deberían ahorrarse unos 15 minutos. Los shaders encontrados son los mismos.

## 1.1.6 (2026-12-17, publicada dentro de 1.1.8)

- **Mario Kart World en teléfonos de 12 GB sin "Try anyway":** el chequeo de memoria pedía un teléfono de 16 GB; ahora pide 12 GB, porque corre en el Galaxy Z Fold 6.

## 1.1.5 (2026-12-17, publicada dentro de 1.1.8)

- **Mario Kart World 1.9.0 sin el aviso "Unsupported game version":** la app la reconoce como versión soportada y abre sin pedir **Play anyway**. Prepararla de cero todavía pasa por **Try anyway**.

## 1.1.4 (2026-12-17, publicada dentro de 1.1.8)

- **El jugador de Switch 2 con el logo de 3decker-NX:** el primer ícono de jugador (antes la estrella fugaz de Asterwake) es tu logo, en el botón de arriba y en la página de jugadores.

## 1.1.3 (2026-12-17, publicada dentro de 1.1.8)

- **Switch 2 sin rastro de Asterwake en pantalla:** los textos dicen 3decker-NX, el logo de 3decker reemplaza la nave de Asterwake (y su parpadeo), y el enlace de GitHub lleva a 3decker-NX (la ayuda de los logs sigue en los documentos de Asterwake). El crédito al motor Asterwake (GPL-3.0) queda en Ajustes.
- **El fondo de Switch 2 con la cuadrícula de 3decker**, y el usuario en cian.
- **Títulos completos en la pantalla de afuera:** "3decker-NX" se achica para caber al lado de los botones, en Home y en Switch 2.
- **El librito de Home lleva a la página de 3decker-NX** en GitHub.
- **Drivers Turnip en el lado Switch 2:** vienen los tres de Asterwake (Turnip_c5ef4bd_universal_oq, el de "sin esperas de consultas" y el v27.0.0-R3). Mario Kart World 1.9.0 se cerraba con el driver de Qualcomm del teléfono; con Turnip c5ef4bd corría estable en Asterwake.
- **Captain Toad: Treasure Tracker 1.3.0:** la update v196608 queda registrada, así que se prepara sin **Try anyway** (con sus dos DLC). Corre a 60 fps en el Fold 6.

## 1.1.2 (2026-12-17, publicada dentro de 1.1.8)

- **Switch 2 con el look de 3decker-NX:** el lado Switch 2 usa los colores de 3decker (azul marino, cian y violeta), su fondo, tu logo y el título "3decker-NX / Switch 2".
- **Botón Switch 2 más claro:** en Home, un control con la palabra "Switch 2" al lado.

## 1.1.1 (2026-12-17, publicada dentro de 1.1.8)

- **Mario Kart World 1.9.0 en el lado Switch 2:** el límite de 30 y 20 fps mantiene la velocidad normal de las carreras, y la relación de aspecto (21:9, 4:3, 10:9, 1:1) funciona como en 1.8.0. La 1.9.0 se prepara con **Try anyway**.

## 1.1.0 (2026-12-17, publicada dentro de 1.1.8)

- **Switch 1 y Switch 2 en una sola app:** el motor de Switch 2 de Asterwake 1.3.4 (GPL-3.0, github.com/Link-248/asterwake) viene dentro de 3decker-NX. Toca **Switch 2** arriba en Home para abrir su biblioteca, con sus 13 juegos de Switch 2. Sus packs, saves, keys y ajustes van aparte de los de Switch 1.
- Un juego de Switch 2 añadido en la biblioteca de Switch 1 te dice que lo abras en el lado Switch 2.

## 1.0.3 (2026-12-16)

- **Notas más cortas:** el changelog muestra la identidad de la app, la pantalla y la generación de cuadros, los juegos guest Vulkan y la tabla de juegos.

## 1.0.2 (2026-12-16)

- **Changelog dentro de la app:** Ajustes › Updates › Changelog muestra estas notas y todo lo que distingue a 3decker-NX de Peanuts, sin conexión.

## 1.0.1 (2026-12-16)

- **Mortal Kombat 1:** perfil nuevo, provisional. Sus 27,925 shaders (LZ4, sin Oodle) ya están separados. Toca **Build** en la biblioteca; falta probarlo en el teléfono.

## 1.0.0 (2026-12-16)

Primera versión privada. Reúne todo el trabajo anterior (descrito abajo). Además:

- **Super Mario Galaxy 1 y 2** vuelven a la lista de juegos de la app.
- **Devil May Cry 3 Special Edition** se agrega a la lista de juegos, como en Cherry Native.

