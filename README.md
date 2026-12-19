# VoteNama – UP 403 seats reels
Project source + schedule (`schedule/schedule.csv`) + video staging (`videos/`, temporary, must stay public until Meta has fetched them).
Daily job: `python3 src/daily_run.py render` renders only the reels due today (Sarvam voice, key from env `SARVAM_API_KEY`).
