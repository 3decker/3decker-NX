# Russian (i18n/ru.tsv): words to keep to

Style: plain, neutral Russian as Android's own settings write it; "вы" in lower case and only where the sentence needs it; buttons in the infinitive ("Удалить"),
titles short. Always "ё". Only the first word of a title takes a capital. A full stop where the English has one. Quotes are «».
{} keep their count and order. Product, game, console and driver names, option values and file names stay as written. A setting's name reads the same everywhere.
No sentence promises more than the English one.

**A name in {} never changes its ending**: build the sentence so that it stands in the nominative ("Убрать {}?", "игра {}", "для игры {}", "{}: сохранение"), not
"в {}" or "от {}" where Russian would change the name. A gender the code does not know is avoided: "Готово: {}" and not "{} готова".

**Counted words**: the code gives the word right after a number its form (RussianText.counts: 1 файл, 2 файла, 5 файлов, 21 файл; after "из", "для", "до", "более"
and the like 1 файла, 5 файлов). So in a row with {} or a number write the many form right after it ("{} файлов"), and the one form in the row the English has for
one ("{} file": "{} файл", "1 game": "1 игра"). It knows only the words of its list: игра, файл, папка, сохранение, копия, шейдер, минута, секунда, час, день, кадр,
мод, чит, драйвер, устройство, игрок, пользователь, отчёт, комплект, страница, настройка, кнопка, версия, раз, шаг, обновление, подготовка, место, изменение,
ошибка, геймпад, переключатель, строка, звезда, телефон, часть, рывок, картинка, экран, символ, текстура, скин, нажатие, предмет, друг, комната, настройка, ось,
пиксель, эмулятор, этап. An adjective or a verb beside the number does not change: write "Новых шейдеров: {}", "Удалено файлов: {}", "Импортировано: {} сохранений".

| English | Russian |
|---|---|
| Prepare / Prepare again / Preparing / Prepared / Not prepared yet | Подготовить / Подготовить заново / Подготовка / Подготовлено / Ещё не подготовлено |
| build (verb; noun: what Prepare makes), Builds (the page) | подготовить; подготовка, подготовленная игра; Подготовка |
| build kit / mod kit | комплект подготовки / комплект мода |
| game files, file / dump / folder | файлы игры, файл / дамп / папка |
| pack | пакет |
| save (the game's data; noun) / save data / save folder / saves folder | сохранение / данные сохранения / папка сохранения / папка сохранений |
| to save (a file, a layout) / to save in the game | сохранить / сохраниться в игре |
| save state / load state / slot | состояние (Сохранить состояние) / Загрузить состояние / слот |
| back up / backup / restore | создать резервную копию / резервная копия / восстановить |
| Back up saves / Restore saves / Import save (buttons) | Копия сохранений / Восстановить сохранения / Импорт сохранения |
| delete / remove / remove from the list / clear / replace / overwrite, write over | удалить / убрать / убрать из списка / очистить / заменить / перезаписать, записать поверх |
| import / export / copy / move | импортировать (Импорт) / экспортировать (Экспорт) / скопировать (a copy: копия) / переместить |
| lost (progress) / cannot be undone | будет потерян / это нельзя отменить |
| install / settings / uninstall the app | установить / настройки / удалить приложение |
| update (noun, verb) / DLC, add-on | обновление, обновить / DLC, дополнение |
| driver / system driver, System | драйвер / системный драйвер, Системный |
| shader / shader cache / pipeline / texture / engine | шейдер / кэш шейдеров / конвейер / текстура / движок |
| keys / firmware | ключи / прошивка |
| mod / cheat / game code, code mod | мод / чит / код игры, мод кода |
| companion / dual-screen companion | компаньон / компаньон для второго экрана |
| second screen / bottom screen / monitor | второй экран / нижний экран / монитор |
| frame / frame rate / frame rate cap / frame generation / stutter | кадр / частота кадров / предел частоты кадров / генерация кадров / рывки |
| resolution / resolution scale / upscaler / aspect ratio | разрешение / масштаб разрешения / апскейлер / соотношение сторон |
| Docked / Handheld | В доке / Портативный |
| Game owned (frame rate) | Как решит игра |
| profile (of a game; of controls) | профиль |
| Home (the app's first page) / game page / in-game panel / overlay / pop-up | Главная / страница игры / панель в игре / оверлей / всплывающее сообщение |
| home screen (the phone's) / shortcut | домашний экран / ярлык |
| controller / on-screen controls / layout / stick / trigger | геймпад / экранные кнопки / раскладка / стик / триггер |
| Back (the phone's button) | Назад |
| tap / hold / swipe / press | коснуться (Коснитесь) / удерживать / провести / нажать |
| log / report / crash / hang, freeze | журнал / отчёт / вылет (игра вылетела) / зависание |
| phone / device / storage / free space / memory, RAM | телефон / устройство / хранилище / свободное место / память, ОЗУ |
| console | консоль |
| player / user / team / app | игрок / пользователь / команда / приложение |
| start (a game) / play / stop / restart the game | запустить / играть / остановить / перезапустить игру |
| at the next start | со следующего запуска |
| queue / queued | очередь / в очереди |
| Default / Recommended / Automatic, Auto / Experimental / Untested / On / Off | По умолчанию / Рекомендуется / Автоматически, Авто / Экспериментально / Не проверено / Вкл. / Выкл. |
| On: / Off: / On. / Off. (before an explanation) | Вкл.: / Выкл.: / Включено. / Выключено. |
| background (running in) / background (of a page) | фон |
| theme / haptics / rumble | тема / виброотклик / вибрация |
| Heat guard / Light mode / Battery saver / GPU clock / Smart performance | Защита от перегрева / Лёгкий режим / Экономия заряда / Частота GPU / Умная производительность |
| room / host / friend | комната / хозяин / друг |

No native speaker has checked this table yet. Corrections from players are welcome.
