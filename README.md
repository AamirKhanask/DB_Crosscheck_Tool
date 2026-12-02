# MW Live Report Check

A small Windows app that cross-checks a **filled customer database** (MW Design Database) against the **MW Live Report**
(NMS Microwave Link Report, `.xls` or `.xlsx`). Both files are only read; the result is saved as a new Excel file.

## The window (v2.0)
* Game-style splash, Bismillah header, live clock, and a sky greeting that follows the real time of day (sun, moon, stars,
  clouds). Click the greeting to set the name it uses.
* Rotating Ayat and Ahadith (with references) and a never-ending stream of motivational / light-hearted quotes (click for the
  next one).
* **CupCake the puppy** pops in with reminders: water (hourly), eye breaks, stretching, breakfast / lunch / chai / dinner, and
  bedtime. The bell button in the header turns reminders on or off; the heart button says hi.

## Use
1. **Live Check** page: *Browse* (or drag and drop) the filled customer database and the MW Live Report. Each file is read on
   its own thread, so you can pick the second one while the first is still being read; *Pick both at once* takes both in one
   dialog. The right sheet and header row are found automatically. Choose where to save the result (remembered). Press
   **Run the check**.
2. The summary shows Layer 1 and Layer 2 counts. **Open result Excel** opens the full result.
3. **Results** tab: one line per database row (filter, search); select a row to see every database value next to the Live
   Report value, the Live column used and the verdict.

## The checks (built-in logic, `config/live_check.yaml`)
**Layer 1** - the database row is found in the Live Report by *Unified Link Name* (O) in *A-B* (N), else in *B-A* (O). The
Near End is compared with the Live side whose site it is (normally Source):

| Database | Live Report |
|---|---|
| BD NE TX Frequency | AT Source NE Frequency (AU when the Near End is the Sink) |
| BE FE TX Frequency | AU Sink NE Frequency (AT when the Near End is the Sink) |
| BA Frequency Band | AM Sink Frequency (GHz) |
| BB BW | AV Source NE Radio Work Mode - number before "MHz" |

Numbers are compared as numbers (567557 = 567557.00); `/` in the Live Report = no value. Several channels of one link are
paired by their TX frequencies. Each value: `PASS` or `FAIL - correct is <Live value>`.

**Layer 2** (extra verification, only against the Live rows of the same link):
* NE frequency (BD) found in Source (AT) **or** Sink (AU) - the column and row are named.
* FE frequency (BE) found in the other column of that same Live row.
* Column P (`S3313-S4744_12947-13213_56`) vs its own database row (O, BD/BE, BB) and vs the Live rows of the link
  (AT/AU pair, AV). P lists the two frequencies low-to-high, so they are compared as a pair.

Advanced: to change the logic, copy `config/live_check.yaml` to `config/live_check_user.yaml` and edit it (the app uses the
user file when it exists; `live_check.yaml` itself is rewritten from the .exe on every start).

## Build the single .exe (once, on a PC with Python 3.10+)
Double-click `build_exe.bat` -> `dist\MW_Live_Check.exe`. Give users that one file: no Python, no setup. On first start it
creates `config` (and `Results`) next to itself; if that folder cannot be written it uses `%LOCALAPPDATA%\MW Live Check`.

## Run from source / tests
```
pip install -r requirements.txt
python main.py
pytest tests                                                   # engine tests
python tests/gui_smoke.py <db.xlsx> <live.xls>                 # drives the window, reads both files at once
```
`MWLC_NO_SPLASH=1` skips the splash; `MWLC_HOUR=21.5` previews the sky at any hour. The old Tkinter window is kept in
`backup/app_tkinter_v1.py`.
