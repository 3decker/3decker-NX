// Tests for scrubNames: no name a player typed reaches a public report. node --test names.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { scrubNames, scrubLog, validate } from "./otheremu.js";
import { askFields } from "./askdev.js";

const uid = "0123456789abcdef0123456789abcdef";
const same = (from, to) => assert.equal(scrubNames(from), to);

test("DM_USERS: one or several users, spaces, commas, quotes, unicode; the lines around stay", () => {
  same(`a\n[nxlaunch] env DM_USERS=<hex>:Ana\nb`, "a\n[nxlaunch] env DM_USERS=<name>\nb");
  same(`[nxlaunch] env DM_USERS=${uid}:Ana Mar%C3%ADa "la" 'x',<hex>:Q%2CR (2):=z,<hex>:%E3%81%82\r\n[nxlaunch] env DM_LANG=es`, "[nxlaunch] env DM_USERS=<name>,<name>,<name>\r\n[nxlaunch] env DM_LANG=es");
  same(`env DM_USERS=<hex>:ñandú 😀`, "env DM_USERS=<name>");
  same(`env DM_USER=${uid}\nenv DM_USER_IMAGES=<path>`, "env DM_USER=<hex>\nenv DM_USER_IMAGES=<path>");
  same("env DM_NICK=Ana B\nenv DM_KBD=hola", "env DM_NICK=<name>\nenv DM_KBD=<name>");
});

test("the engines' account lines keep the counts", () => {
  same("[dm] account: 2 user(s), the game starts with Ana (la 1) (<hex>)", "[dm] account: 2 user(s), the game starts with <name> (<hex>)");
  same(`[dm] account: 1 user(s), the game starts with Ana (${uid})`, `[dm] account: 1 user(s), the game starts with <name> (${uid})`);
  same("[dm] account: user selector: Ana (x) (1 of 2 offered)", "[dm] account: user selector: <name> (1 of 2 offered)");
  same("[dm] [RED] account: DM_USERS entry \"zz:Ana, \"B\"\" is not <32 hex digits>:<name>: left out", "[dm] [RED] account: DM_USERS entry <name>");
  for (const l of ["[dm] account: user selector cancelled", "[dm] account: user selector: every user is on the game's list of users not to offer: cancelled",
    "[dm] account: 2 user(s), the game starts with user 2 (<hex>)", "[dm] account: user selector: user 1 (2 of 2 offered)", "[nxlaunch] user selector: not in this host (the preselected user)"]) same(l, l);
});

test("what was typed in a game's keyboard goes; the game's title and the limits stay", () => {
  same("[dm] swkbd: title 'Your name?' initial 'Ana' limit 10 min 1 → OK 'Ana'S'\n[dm] next 'x'", "[dm] swkbd: title 'Your name?' initial <name> limit 10 min 1 → OK <name>\n[dm] next 'x'");
  same("[dm] swkbd: title '' initial '' limit 10 min 1 → cancel", "[dm] swkbd: title '' initial <name> limit 10 min 1 → cancel");
  same("[dm] swkbd: inline keyboard 0x7f → OK 'two\nlines'\n[dm] after", "[dm] swkbd: inline keyboard 0x7f → OK <name>\n[dm] after");
  same("[dm] swkbd: inline keyboard 0x7f → OK 'cut…\n[dm] after 'q'", "[dm] swkbd: inline keyboard 0x7f → OK <name>\n[dm] after 'q'");
  same("[dm] swkbd: the game's text check refused 'Ana' (result 1): \"no\", asking again", "[dm] swkbd: the game's text check refused <name> (result 1): \"no\", asking again");
  same("[dm] swkbd: the game's text check asks to confirm 'Ana' (\"sure?\"): taken as confirmed", "[dm] swkbd: the game's text check asks to confirm <name> (\"sure?\"): taken as confirmed");
  same('mp: node 2 joins ("Ana "B"", LocalCommunicationVersion 3) as x', "mp: node 2 joins (<name>, LocalCommunicationVersion 3) as x");
  same('mp: join from link 1 ("Ana", LocalCommunicationVersion 3) refused: 0x1', "mp: join from link 1 (<name>, LocalCommunicationVersion 3) refused: 0x1");
});

test("internet play's room code", () => {
  same("internet play: this session's room code is AB12-CD34-EF56-GH78; visitors need it (set DM_COOP_ROOM to keep one)", "internet play: this session's room code is <code>; visitors need it (set DM_COOP_ROOM to keep one)");
  same("internet play: room code AB12-CD34-EF56-GH78\n[nxlaunch] env DM_COOP_ROOM=AB12CD34EF56GH78", "internet play: room code <code>\n[nxlaunch] env DM_COOP_ROOM=<code>");
  for (const l of ["mp: station link 2 up, room code proven", "room code <code>", "driver UUID 0a1b2c3d-0a1b-0a1b-0a1b-0a1b2c3d4e5f", "DM_COOP_ROOM="]) same(l, l);
});

test("other emulators' logs: user and nickname values", () => {
  same("[  1.0] Config <Info> WebService.eden_username: Ana, la de B", "[  1.0] Config <Info> WebService.eden_username: <name>");
  same("called, username='Ana B', timestamp=01, uuid=2", "called, username=<name>, timestamp=01, uuid=2");
  same('{"nickname": "Ana", "level": 3}\nPlayerName = Ana', '{"nickname": <name>, "level": 3}\nPlayerName = <name>');
  for (const l of ["nn::account::GetNickname::x", "game: Name of the game", "[dm] [game] enum 3, name OwnOnlineGamerTag", "file name: a", "nickname: <name>"]) same(l, l);
});

test("every text of a post, twice the same as once, and quick on odd input", () => {
  const line = "[nxlaunch] env DM_USERS=<hex>:Zoraida";
  const v = validate({ kind: "other_emu", title: "[Other emulator] G", report: "format: 1\ncategory: other_emu\nresult: works\nnote: " + line, what: line, log: line });
  assert.ok(!JSON.stringify(v).includes("Zoraida"));
  assert.ok(!JSON.stringify(askFields({ kind: "question", source: "app", question: line, log: line })).includes("Zoraida"));
  const all = [line, "account: 1 user(s), the game starts with Ana (<hex>)", "swkbd: title 'T' initial 'A' limit 1 min 1 → OK 'A'", "username: Ana"].join("\n");
  assert.equal(scrubLog(scrubLog(all)), scrubLog(all));
  const t = Date.now();
  for (const x of ["swkbd: title '", "username", "username: ", "account: user selector: ", "DM_USERS=,", "swkbd: OK '\n", "mp: node 1 joins (\""]) scrubLog(x.repeat(5000));
  scrubLog(("[dm] account: 1 user(s), the game starts with Ana (<hex>)\n").repeat(9000));
  assert.ok(Date.now() - t < 3000, Date.now() - t);
});
