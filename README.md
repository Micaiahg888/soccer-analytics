# Soccer Analytics Platform

A public soccer league feed and a private team workspace. Coaches enter match stats, team notes, and individual feedback. Players see their team’s published recaps.

- [Domain design and access rules](docs/domain-design.md)
- [Implementation changes and privacy review](docs/changes-and-privacy.md)
- [Encryption foundation and references](docs/encryption-foundation.md)
- [RSA feedback demo and Windows setup](docs/rsa-feedback-demo.md)

## Run locally on Windows

1. Open the downloaded project folder that contains `app.py` in PowerShell.
2. Run these commands one at a time:

   ```powershell
   py -m venv venv
   .\venv\Scripts\python.exe -m pip install -r requirements.txt
   .\venv\Scripts\python.exe -m flask --app app run --port 5001
   ```

3. Open the [league feed](http://127.0.0.1:5001/) and leave PowerShell open.

A new local app creates `soccer.db` at the project root. To use data from the previous version, stop the old app, back up its `soccer.db`, and copy it into this folder before starting the new app. Compatible old player stats are migrated into private drafts. Existing teams, players, fixtures, and scores are kept. Legacy opponent names stay as external text because old fixtures have no opposing team ID.

## Create a team or join one

On the sign-in page, choose **Create a coach account and team**. Enter your name, a new team name, email, and a password of at least 12 characters. The new coach account can manage only its own team. Existing teams and accounts remain available through sign-in. Players still register using a coach invitation.

For an administrator-managed league, set `SOCCER_COACH_SIGNUP=0` to hide and disable self-service registration. It also defaults to disabled when `SOCCER_HTTPS=1` is set. An operator can use the following commands in PowerShell to create teams and assign coaches:

```powershell
.\venv\Scripts\python.exe -m flask --app app accounts add-team "Harbor FC"
.\venv\Scripts\python.exe -m flask --app app accounts teams
.\venv\Scripts\python.exe -m flask --app app accounts add-coach 1
```

Use the actual ID shown by `accounts teams`. The team name appears publicly in the league filter. Home-team coaches can enter final scores for their own fixtures, including games against registered opponents. Opponent approval is not part of this version.

## View analytics

- **My Team** shows matches played, win–draw–loss record, goals for, goals against, and win rate. It uses final scores, including away fixtures.
- **Roster → Player** shows appearances, minutes, goals, assists, and goals per 90. It uses published recaps for completed matches. An all-zero stat line does not count as an appearance. A dash indicates a rate with no denominator.
- **Compare players** uses the same five metrics for two players on your team.

If you already have `soccer_demo.db`, copy it beside `app.py` and set `SOCCER_DATABASE` to its absolute path before starting Flask. The RSA demo adds a schema column automatically. Use the [RSA feedback demo](docs/rsa-feedback-demo.md) to configure keys and encrypt notes on a copy of your database.

## Run the tests

```powershell
.\venv\Scripts\python.exe -m pip install pytest
.\venv\Scripts\python.exe -m pytest -q
```

The tests create separate temporary databases. For local development, the app generates a session key under `instance/`. For an HTTPS deployment, supply a shared random `SOCCER_SECRET_KEY`, set `SOCCER_HTTPS=1`, and use `SOCCER_DATABASE` to point to private persistent storage. Read the [privacy review](docs/changes-and-privacy.md#limits-before-use-with-real-player-data) before using real information.
