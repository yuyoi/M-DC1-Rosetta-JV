// The colour screen (NV3007, 428x142) and the buttons that steer it. Looks like the S2000's: lists with a coloured bar, as long as they need to be.
// Five buttons do everything: NEXT, PREVIOUS, OK, BACK, PART, and a sixth plays a note. Which ones they are is taught once on the screen (or on the lab page).
// Everything is drawn in memory first and only sent when something changed.
#pragma once
#include "nv3007.h"
#include "library.h"
#include "panel.h"
#include "edit.h"
#include "theme.h"
#include "cover.h"

namespace ui {
enum View { PATCHES, MENU, BANKS, LEARN, PAGES, PARAMS, NAMING, COVER };
enum Item { M_EDIT, M_FX, M_BANK, M_PART, M_SAVE, M_OVER, M_UNDO, M_PANIC, M_LOOK, M_LEARN, M_WIFI, NITEMS };
static const char* const ITEM[NITEMS] = {"EDIT SOUND", "EFFECTS", "BANK", "PART", "SAVE AS NEW", "SAVE OVER", "UNDO EDITS", "ALL NOTES OFF", "COLOURS", "TEACH THE BUTTONS", "PHONE"};
constexpr int NROLES = 6; static const uint8_t ROLE[NROLES] = {panel::NAV_NEXT, panel::NAV_PREV, panel::NAV_OK, panel::NAV_BACK, panel::NAV_PART, panel::PREVIEW};
static const char* const ASK[NROLES] = {"NEXT", "PREVIOUS", "OK", "BACK", "PART", "PLAY A NOTE"};
static const char* const HINT[NROLES] = {"Value, arrow right", "Value, arrow left", "Enter", "Exit", "Part", "Patch"};
constexpr uint32_t REST_MS = 180, REPEAT_AFTER = 400, REPEAT_MS = 90, IDLE_MS = 20000, LEARN_MS = 45000, TOAST_MS = 2200;

static Screen tft; static LGFX_Sprite pic; static bool ready = false, dirty = true; static uint32_t frames = 0;
static String (*address)() = nullptr;                             // what to type on the phone
static View view = COVER; static int at = 0, item = 0, bankAt = 0, page = 0, row = 0; static bool editing = false, sure = false;       // editing = the arrows change the value; sure = OK once more overwrites
static String bank, seenBank; static int seenSlot = -2; static uint32_t seenRev = 0;   // the bank on the screen, and what the library said last time we looked
static uint32_t loadAt = 0, lastKey = 0, repeatAt = 0, toastAt = 0, leaveAt = 0; static int repeatDir = 0, repeats = 0; static String toast; static bool toastBad = false;
static int learnN = 0; static uint8_t learnK[NROLES]; static bool learnOffered = false, learnAuto = false, wasAlive = false;
static std::vector<lib::Info> list; static char nm[jvpatch::NAME]; static int nmAt = 0;
static const char LETTERS[] = " ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-+&'./#";

static void say(const String& s, bool bad = false) { toast = s; toastBad = bad; toastAt = midiio::stamp(); dirty = true; }
static void check(bool ok, const String& good = "") { if (!ok) say(lib::why, true); else if (good.length()) say(good); }
static void show(View v) { if (view == MENU && item == M_LOOK) theme::save(); view = v; editing = sure = false; dirty = true; lastKey = millis(); }
static int patches() { return bank.length() && lib::open(bank) ? lib::count : 0; }
static int wrap(int v, int n) { return n < 1 ? 0 : (v % n + n) % n; }
static bool savedHere() { return lib::slot >= 0 && lib::bank.length() && lib::have(lib::bank); }

// ---- drawing
constexpr int W = 428, H = 142, TOP = 26, ROW = 29, ROWS = 4;      // 26 + 4 x 29 = 142, as on the S2000
static uint16_t rgb(uint32_t c) { return lgfx::color565(c >> 16, c >> 8 & 255, c & 255); }
constexpr uint32_t WARN = 0xFFB086;
static const lgfx::IFont* font(int size) { static const lgfx::IFont* const F[4] = {&lgfx::fonts::FreeSansBold24pt7b, &lgfx::fonts::FreeSansBold18pt7b, &lgfx::fonts::FreeSansBold12pt7b, &lgfx::fonts::FreeSansBold9pt7b}; return F[size]; }
static int wide(const String& s, int size) { pic.setFont(font(size)); return pic.textWidth(s.c_str()); }
// Text that never runs out of its space: a smaller letter first, then cut with "..". Returns how wide it became.
static int text(String s, int x, int mid, int room, int f, uint32_t c, bool right = false) {
  while (f < 3 && wide(s, f) > room) f++;
  if (wide(s, f) > room) { while (s.length() && wide(s + "..", f) > room) s = s.substring(0, s.length() - 1); s = s + ".."; }
  int w = wide(s, f); pic.setTextDatum(right ? lgfx::textdatum_t::middle_right : lgfx::textdatum_t::middle_left); pic.setTextColor(rgb(c)); pic.drawString(s.c_str(), x, mid + (f == 3 ? 0 : 1)); return w;
}
static void bar(int x0, int y, int w, int h, int r = 6) {          // the coloured bar with round corners; its colours belong to the place on the screen
  for (int x = 0; x < w; x++) { int e = min(x, w - 1 - x), cut = e < r ? r - (int)sqrtf(r * r - (r - e) * (r - e)) : 0; pic.drawFastVLine(x0 + x, y + cut, h - 2 * cut, rgb(theme::ramp[(x0 + x) * 255 / W])); }
}
struct Row { String no, name, value; };
static void line(const Row& r, int y, int h, int end, bool on, int size) {
  const auto& t = theme::t(); int x = 16, mid = y + h / 2; uint32_t ink = on ? t.ink : t.dim; if (on) bar(4, y, end - 4, h - 1); end -= 12;
  if (r.no.length()) { text(r.no, x, mid, 48, size ? size : 2, ink); x += 54; }
  if (r.value.length()) { int name = wide(r.name, size), w = max(60, end - x - name - 18), vw = min(wide(r.value, size), w);
    if (on && editing) { pic.fillRoundRect(end - vw - 8, y + 2, vw + 16, h - 5, 5, rgb(t.ink)); ink = theme::ramp[200]; }
    end -= text(r.value, end, mid, w, size, ink, true) + 14; ink = on ? t.ink : t.dim; }
  text(r.name, x, mid, end - x, size, ink);
}
static void rail(int n, int first, int seen) { if (n <= seen) return; int h = H - TOP, a = h * first / n, b = h * (first + seen) / n; pic.fillRect(419, TOP, 4, h, rgb(theme::t().off)); pic.fillRect(419, TOP + a, 4, b - a, rgb(theme::t().dim)); }
static void drawList(int n, int sel, Row (*get)(int), int end = 412) {
  int top = constrain(sel - 1, 0, max(0, n - ROWS)); for (int r = 0; r < ROWS && top + r < n; r++) line(get(top + r), TOP + r * ROW, ROW, end, top + r == sel, 2);
  rail(n, top, ROWS);
}
static Row patchRow(int i) { return {String(i + 1), jvpatch::intact(lib::cur[i]) ? jvpatch::name(lib::cur[i]) : String("(damaged)"), ""}; }
static void drawPatches(int n) {                                  // the chosen patch big, its neighbours small
  constexpr int BIG = H - TOP - 2 * ROW; for (int d : {-1, 1}) { int i = at + d; if (n > 2) i = wrap(i, n); if (i >= 0 && i < n) line(patchRow(i), d < 0 ? TOP : H - ROW, ROW, 412, false, 2); }
  line(patchRow(at), TOP + ROW, BIG + 1, 412, true, 0); if (n > 3) { int h = H - TOP, s = max(10, h * 3 / n), y = TOP + (h - s) * at / (n - 1); pic.fillRect(419, TOP, 4, h, rgb(theme::t().off)); pic.fillRect(419, y, 4, s, rgb(theme::t().dim)); }
}
static Row bankRow(int i) { return {"", list[i].name, list[i].n < 0 ? String("damaged") : String(list[i].n)}; }
static Row menuRow(int i) {
  String v;
  switch (i) {
    case M_BANK: v = bank.length() ? bank : String("none"); break;
    case M_PART: v = String(lib::part + 1); break;
    case M_OVER: v = sure && i == item ? String("SURE?") : savedHere() ? String(lib::slot + 1) : String("--"); break;
    case M_UNDO: v = edit::changed() && savedHere() ? "" : "--"; break;
    case M_LOOK: v = theme::t().name; break;
    case M_WIFI: v = address ? address() : String("--"); break;
  }
  return {"", ITEM[i], v};
}
static Row pageRow(int i) { return {"", edit::PAGES[i].title, ""}; }
static Row paramRow(int i) { const auto& g = edit::PAGES[page]; return {"", g.p[i].name, edit::value(g, g.p[i])}; }
static void thick(float x0, float y0, float x1, float y1) { int n = max(1, (int)max(fabsf(x1 - x0), fabsf(y1 - y0))); for (int i = 0; i <= n; i++) { int x = x0 + (x1 - x0) * i / n, y = y0 + (y1 - y0) * i / n; pic.fillRect(x - 1, y - 1, 3, 3, rgb(theme::ramp[constrain(x * 255 / W, 0, 255)])); } }
static void drawGraph(edit::Graph k) {                            // right of the list: what the numbers look like. A picture to steer by, not a measurement
  constexpr int X = 284, GW = 126, Y = TOP + 6, GH = H - TOP - 14; const auto& t = theme::t(); const uint8_t* d = edit::now.d + edit::base(edit::lead());
  pic.fillRoundRect(X - 6, Y - 5, GW + 12, GH + 10, 6, rgb(t.off)); auto yy = [&](float v) { return Y + GH - 2 - v * (GH - 4); };
  if (k == edit::FILTER) {
    int type = d[0x49]; float c = d[0x4A] / 127.f * .86f + .07f, q = d[0x4B] / 127.f, px = X, py = 0;
    for (int i = 0; i <= GW; i += 2) { float f = (float)i / GW - c; if (type == 2) f = -f; float v = .5f; if (type) { v = f < 0 ? .5f : max(0.f, .5f - f * 3.2f); v += q * .46f * expf(-f * f * 260); } float y = yy(min(v, .98f)); if (i) thick(px, py, X + i, y); px = X + i; py = y; }
    return;
  }
  const bool pitch = k == edit::PITCH_ENV; const uint8_t* e = d + (k == edit::FILTER_ENV ? 0x54 : pitch ? 0x41 : 0x69); float T[4], L[5] = {pitch ? .5f : 0, 0, 0, 0, 0}, sum = 0; 
  for (int i = 0; i < 4; i++) { T[i] = e[2 * i] + 3; sum += T[i]; L[i + 1] = k == edit::VOLUME_ENV && i == 3 ? 0 : e[2 * i + 1] / 127.f; }
  if (pitch) pic.drawFastHLine(X, (int)yy(.5f), GW, rgb(t.dim));
  constexpr int HOLD = 22; float x = X; for (int i = 0; i < 4; i++) { if (i == 3) { thick(x, yy(L[3]), x + HOLD, yy(L[3])); x += HOLD; } float to = x + T[i] / sum * (GW - HOLD); thick(x, yy(L[i]), to, yy(L[i + 1])); x = to; }
}
static void big(const char* a, const String& b, const String& c) { const auto& t = theme::t(); text(a, 14, 45, W - 28, 2, t.dim); text(b, 14, 81, W - 28, 0, 0xFFFFFF); text(c, 14, 122, W - 28, 3, theme::ramp[150]); }
static void drawName() {
  constexpr int CELL = 33, X = 16, Y = 44, CH = 50; const auto& t = theme::t(); bar(X + nmAt * CELL, Y, CELL, CH);
  pic.setFont(font(1)); pic.setTextDatum(lgfx::textdatum_t::middle_center);
  for (int i = 0; i < jvpatch::NAME; i++) { char s[2] = {nm[i], 0}; pic.setTextColor(rgb(i == nmAt ? t.ink : 0xFFFFFF)); if (nm[i] != ' ') pic.drawString(s, X + i * CELL + CELL / 2, Y + CH / 2 + 1); pic.fillRect(X + i * CELL + 4, Y + CH + 4, CELL - 8, 2, rgb(t.off)); }
  text("ARROWS: LETTER   OK: NEXT   BACK: DONE", 14, 122, W - 28, 3, t.dim);
}
static void draw() {
  dirty = false; if (!ready) return; frames++; const auto& t = theme::t(); pic.fillScreen(rgb(t.bg));
  if (view == COVER) { pic.drawPng(COVER_PNG, sizeof COVER_PNG, 0, 0); tft.show(pic); return; }      // the start picture stays until a button is pressed or a sound is loaded
  String title, right = "PART " + String(lib::part + 1); bool alive = panel::alive(); auto of = [](int i, int n) { return String(i + 1) + " / " + String(n); };
  switch (view) {
    case PATCHES: { int n = patches(); title = bank.length() ? bank : String("ROSETTA JV-C");
      if (n) { at = constrain(at, 0, n - 1); drawPatches(n); if (edit::changed()) right = "EDITED     " + right; }
      else if (!lib::disk) big("The library disk doesn't work", "No disk", lib::why);
      else big(bank.length() ? "This bank is empty" : "No sounds here yet", "Add some", address ? "On your phone: " + address() : String());
      break; }
    case MENU: title = "MENU"; right = of(item, NITEMS); drawList(NITEMS, item, menuRow); break;
    case BANKS: title = "BANKS"; if (list.empty()) big("No patches yet", "No banks", ""); else { right = of(bankAt, list.size()); drawList(list.size(), bankAt, bankRow); } break;
    case PAGES: title = "EDIT  " + jvpatch::name(edit::now); right = of(page, edit::FX_PAGE); drawList(edit::FX_PAGE, page, pageRow); break;
    case PARAMS: { const auto& g = edit::PAGES[page]; title = g.title; right = g.where != edit::TONE ? of(row, g.n) : edit::tone ? "TONE " + String(edit::tone) + (edit::isOn(edit::tone) ? "" : " (OFF)") : String("ALL TONES");
      drawList(g.n, row, paramRow, g.graph ? 270 : 412); if (g.graph) drawGraph(g.graph); break; }
    case NAMING: title = "NAME"; right = of(nmAt, jvpatch::NAME); drawName(); break;
    case LEARN: title = "TEACH THE BUTTONS"; right = of(learnN, NROLES); big("Press the button you want for", ASK[learnN], String("Suggestion: ") + HINT[learnN]); break;
  }
  if (!alive) right = "NO M-DC1";
  int rw = text(right, 416, 13, 210, 3, alive ? t.dim : WARN, true); text(title, 12, 13, 416 - 12 - rw - 16, 3, t.dim);
  if (toastAt) { if (toastBad) pic.fillRoundRect(4, H - ROW - 4, 420, ROW + 3, 6, rgb(0x6A2E18)); else { pic.fillRoundRect(4, H - ROW - 4, 420, ROW + 3, 6, rgb(theme::mix(t.bg, theme::ramp[60], 150))); } text(toast, 16, H - ROW / 2 - 3, 396, 2, 0xFFFFFF); }
  tft.show(pic);
}

// ---- what the buttons do
static void nextPart() { lib::setPart((lib::part + 1) % 7); say("Part " + String(lib::part + 1)); }
static void move(int d, int fast = 1) {
  if (view == PATCHES) { int n = patches(); if (!n) return;
    if (edit::changed() && !(leaveAt && millis() - leaveAt < 3000)) { leaveAt = midiio::stamp(); repeatDir = 0; say("Not saved. Again = leave it", true); return; }
    at = wrap(at + d, n); loadAt = midiio::stamp(); if (leaveAt) leaveAt = midiio::stamp(); }
  else if (view == BANKS) bankAt = wrap(bankAt + d, list.size());
  else if (view == PAGES) page = wrap(page + d, edit::FX_PAGE);
  else if (view == PARAMS) { const auto& g = edit::PAGES[page]; if (editing) edit::turn(g, g.p[row], d * fast); else row = wrap(row + d, g.n); }
  else if (view == NAMING) { const char* p = strchr(LETTERS, nm[nmAt]); constexpr int n = sizeof LETTERS - 1; nm[nmAt] = LETTERS[wrap((p && *p ? p - LETTERS : 0) + d, n)]; }
  else if (view == MENU && !editing) { item = wrap(item + d, NITEMS); sure = false; }
  else if (view == MENU && item == M_PART) lib::setPart(wrap(lib::part + d, 7));
  else if (view == MENU && item == M_LOOK) theme::use(wrap(theme::now + d, theme::N));
  dirty = true;
}
static void toLearn() { learnN = 0; learnOffered = true; learnAuto = false; show(LEARN); }
static void saved(bool ok) { if (ok) { bank = lib::bank; at = lib::slot;  } check(ok, ok ? "Saved: " + String(at + 1) + " " + jvpatch::name(lib::cur[at]) : String()); }
static void saveNew() { String b = bank; if (!b.length() && !lib::create("My patches", b)) { check(false); return; } saved(lib::save(b, -1, "")); }
static void enter() {
  if (editing) { editing = false; dirty = true; return; }
  if (view == PATCHES) { item = M_EDIT; show(MENU); return; }
  if (view == BANKS) { if (!list.empty()) { bank = list[bankAt].name; at = 0; show(PATCHES); if (patches()) loadAt = midiio::stamp(); } return; }
  if (view == PAGES) { row = 0; show(PARAMS); return; }
  if (view == NAMING) { if (++nmAt < jvpatch::NAME) dirty = true; else { nmAt = 0; edit::nameTo(nm); show(PARAMS); } return; }
  if (view == PARAMS) { const auto& g = edit::PAGES[page]; if (g.where == edit::PATCH && g.p[row].at == edit::NAME_AT) { memcpy(nm, edit::now.d, sizeof nm); nmAt = 0; show(NAMING); } else editing = dirty = true; return; }
  switch (item) {
    case M_EDIT: if (edit::read()) { page = 0; show(PAGES); } else check(false); break;
    case M_FX: if (edit::readFx()) { page = edit::FX_PAGE; row = 0; show(PARAMS); } else check(false); break;
    case M_BANK: list = lib::banks(); bankAt = 0; for (size_t i = 0; i < list.size(); i++) if (list[i].name == bank) bankAt = i; show(BANKS); break;
    case M_PART: case M_LOOK: editing = true; break;
    case M_SAVE: saveNew(); break;
    case M_OVER: if (!savedHere()) say("Nothing to save over yet", true); else if (!sure) { sure = true; say("Replaces " + String(lib::slot + 1) + ". OK = yes"); } else { sure = false; saved(lib::save(lib::bank, lib::slot, "")); } break;
    case M_UNDO: if (!edit::changed() || !savedHere()) say("Nothing to undo"); else check(lib::load(lib::bank, lib::slot), "Back to the saved sound"); break;
    case M_PANIC: panel::cc(120, 0); panel::cc(123, 0); say("Quiet"); break;
    case M_LEARN: toLearn(); break;
  }
  dirty = true;
}
static void back() {
  if (editing || sure) { if (view == MENU && item == M_LOOK) theme::save(); editing = sure = false; dirty = true; toastAt = 0; return; }
  switch (view) {
    case NAMING: edit::nameTo(nm); show(PARAMS); break;
    case PARAMS: show(page == edit::FX_PAGE ? MENU : PAGES); break;
    case PAGES: case BANKS: show(MENU); break;
    case MENU: show(PATCHES); break;
    default: break;
  }
}
static void nav(uint8_t a, bool down) {
  lastKey = millis(); if (down && toastAt) { toastAt = 0; dirty = true; } if (a == panel::NAV_NEXT || a == panel::NAV_PREV) { int d = a == panel::NAV_NEXT ? 1 : -1; if (!down) { if (repeatDir == d) repeatDir = 0; return; } repeatDir = d; repeats = 0; repeatAt = millis() + REPEAT_AFTER; move(d); return; }
  if (!down) return;
  if (a == panel::NAV_OK) enter(); else if (a == panel::NAV_BACK) back(); else if (view == PAGES || view == NAMING || (view == PARAMS && edit::PAGES[page].where != edit::TONE)) return;
  else if (view == PARAMS) { edit::tone = (edit::tone + 1) % 5; dirty = true; } else nextPart();                                                  // while editing a tone, PART goes through the tones
}
static bool key(uint8_t k, bool down) {                           // every button comes by here first; true = it was for us
  static uint16_t woke = 0;                                       // the press that takes the start picture away does nothing else
  if (view == COVER && down) { woke |= 1 << k; show(PATCHES); return true; }
  if (!down && woke >> k & 1) { woke &= ~(1 << k); return true; }
  if (view != LEARN) return false;
  if (!down) return true;
  lastKey = millis(); for (int i = 0; i < learnN; i++) if (learnK[i] == k) { say(String("That one is ") + ASK[i] + " already", true); return true; }
  learnK[learnN++] = k; dirty = true; toastAt = 0; if (learnN < NROLES) return true;
  for (int i = 0; i < 16; i++) for (uint8_t r : ROLE) if (panel::act[i] == r) panel::act[i] = panel::NOTHING;
  for (int i = 0; i < NROLES; i++) panel::act[learnK[i]] = ROLE[i];
  learnN = 0; panel::saveActs(); show(PATCHES); say("Buttons are set"); return true;
}

static void begin() {
  panel::onNav = nav; panel::onKey = key; theme::load();
  pic.setPsram(true); pic.setColorDepth(16); ready = pic.createSprite(W, H) != nullptr && tft.init(); if (!ready) { Serial.println("screen: no memory or no driver"); return; }
  tft.setRotation(TFT_ROTATION); tft.setBrightness(TFT_BRIGHT); draw();
}
static void poll() {
  uint32_t now = millis();
  if (repeatDir && (int32_t)(now - repeatAt) >= 0) { if (panel::held) { repeats++; move(repeatDir, repeats > 20 ? 5 : repeats > 8 ? 2 : 1); repeatAt = now + REPEAT_MS; lastKey = now; } else repeatDir = 0; }       // a held arrow speeds up on long ranges
  if (loadAt && !repeatDir && now - loadAt >= REST_MS && !dirty) { loadAt = 0; check(lib::load(bank, at)); seenBank = lib::bank; seenSlot = lib::slot; }      // the list runs ahead, the sound follows when it stops
  if (!loadAt && (lib::slot != seenSlot || lib::bank != seenBank || lib::rev != seenRev)) {                                                   // the phone or another button did something
    if ((lib::slot != seenSlot || lib::bank != seenBank) && lib::bank.length()) { bank = lib::bank; at = max(0, lib::slot); }
    if (view == COVER && seenSlot != -2 && lib::slot >= 0) show(PATCHES);
    seenSlot = lib::slot; seenBank = lib::bank; seenRev = lib::rev; dirty = true; list = lib::banks(); bankAt = wrap(min(bankAt, (int)list.size() - 1), list.size());
    if (bank.length() && !lib::have(bank)) bank = ""; if (!bank.length() && !list.empty()) { bank = list[0].name; at = 0; }
  }
  if ((view == PAGES || view == NAMING || (view == PARAMS && page != edit::FX_PAGE)) && !edit::fresh()) { bool ok = edit::read(); show(ok ? view == NAMING ? PARAMS : view : MENU); check(ok); }      // another patch or part came in meanwhile
  bool alive = panel::alive(); if (alive != wasAlive) { wasAlive = alive; dirty = true; }
  static uint8_t seenPart = 255; if (seenPart != lib::part) { seenPart = lib::part; dirty = true; }
  bool any = false; for (uint8_t a : panel::act) any |= a != panel::NOTHING;
  if (alive && panel::on && !learnOffered && view == PATCHES) { if (any) learnOffered = true; else { toLearn(); learnAuto = true; } }
  if (view == LEARN && ((learnAuto && any) || !panel::on)) show(PATCHES);       // set on the phone meanwhile, or the buttons were given back
  if ((view == MENU || view == BANKS || view == LEARN) && !panel::held && now - lastKey > (view == LEARN ? LEARN_MS : IDLE_MS)) show(PATCHES);
  if (view == PATCHES && !panel::held && now - lastKey > IDLE_MS && lib::disk && !patches()) show(COVER);      // nothing to list: the start picture      // the editor stays open
  if (toastAt && now - toastAt > TOAST_MS) { toastAt = 0; dirty = true; }
  if (dirty) draw();
}
}  // namespace ui
