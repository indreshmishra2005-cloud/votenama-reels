# VoteNama – UP 403 seats reels
Project source + schedule (`schedule/schedule.csv`) + video staging (`videos/`, temporary, must stay public until Meta has fetched them).
Daily job: `python3 src/daily_run.py render` renders only the reels due today (Sarvam voice, key from env `SARVAM_API_KEY`).

## Series
- **UP की 403 सीटें** (VN-xxx, 2 reels a day): `src/render_episode.py` + series intro, plan in `plan/VoteNama_Plan.md`, tickets in `schedule/schedule.csv`.
- **कांटे की टक्कर** (CM-001..CM-010, one reel a day, 21:00 IST from 23 Dec 2026): the ten closest 2022 contests, counted down #10 -> #1.
  Renderer `src/close_series.py DAY` (hook -> UP map zoom -> Yogi/Akhilesh/third-force faces -> blank "guess who won" scoreboard ->
  live count -> reveal -> twists -> tomorrow's teaser). Plan `plan/Close_Margin_Series.md`, tickets `schedule/close_margin.csv`
  (regenerate with `python3 src/build_close_series.py --start YYYY-MM-DD --time HH:MM`). `daily_run.py render/mark/clean` handle both series.
