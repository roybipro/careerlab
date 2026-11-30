# Two-minute demo script

A walkthrough for a screen recording or a live demo. It runs about 2 minutes. Use the demo
account from the seed script so the dashboard already has data:

```bash
docker compose exec -e DEMO_PASSWORD='choose-a-password' api python scripts/seed_demo.py
```

Sign in as `demo@example.com` before you start recording. Use a desktop-width window, and
a phone-width window for the last step.

| Time | Screen | Say and do |
|---|---|---|
| 0:00 to 0:10 | Login page, then dashboard | "CareerLab is one place for job applications, research opportunities, contacts and deadlines." Sign in (email/password, or Google when configured). The dashboard loads. |
| 0:10 to 0:30 | Dashboard | Point at the nine summary cards. "These numbers come from live queries, not stored counts." Show the **Worth a follow-up** nudges card (snooze one or mark a contact as contacted today), the job and opportunity pipelines, upcoming deadlines and recent activity. Click the bell: "It shows reminders that are overdue or due in the next three days." |
| 0:30 to 0:50 | Job Applications, Table & Kanban | Open **Job Applications**, tick two rows to show the floating bulk actions bar, then clear and switch to **Kanban**. Drag a card from Applied to Interview. "The card moves at once and rolls back with a message if the save fails." Open a card's menu: "Every card has a status menu, so it works from the keyboard." |
| 0:50 to 1:05 | Job detail, interviews & `/interviews` hub | Open **Fernwood Analytics** (or **Quillstone Systems**). Show the **Interviews** panel (a passed round with rating/questions/thank-you sent and an upcoming `Next` round with `Join link`), notes by kind, linked contact, reminder and the activity timeline. Press `g` then `i` to open **Interviews** (`/interviews`) and show upcoming rounds across jobs and research opportunities plus the searchable **Question bank**. |
| 1:05 to 1:20 | Research Opportunities, detail | Open **Graduate Research Program in Machine Learning** and tick a document in the checklist ("2 of 5 ready" becomes "3 of 5"), then open **Research Internship in Computational Biology** and point at its **Interviews** panel (a passed talk with questions/rating and an upcoming panel with `Join link`). "This is a program I apply to." |
| 1:20 to 1:40 | Research Projects, detail | Open **Research Projects**, then **Adaptive Sampling for Sparse Sensor Networks**. "This is my own paper. One venue rejected it and I planned another." Show the two submissions and the reviewer feedback. Tick a milestone: "2 of 4 done" becomes "3 of 4". Back on the dashboard, point at the project's deadlines in Upcoming deadlines. |
| 1:40 to 1:50 | Reminders, analytics & shortcuts | Open **Reminders**. Complete the overdue reminder so the header bell drops by one. Open **Analytics** to show the job and research conversion funnels and interview pass rate, then press `?` to open the keyboard shortcuts dialog (including `g` then `i` for **Interviews**, or `⌘K` / `/` for the command palette). |
| 1:50 to 2:00 | Settings, phone width & API docs | Open **Settings** to point at JSON/CSV data export, shrink the window to phone width (the sidebar becomes a menu and the Kanban scrolls sideways), then open `/docs` on the API: "Every endpoint is documented, and every record belongs to one user." |

## Before you record

- Seed fresh data on the day you record. Dates are relative to the day you run the seed, so the
  upcoming deadlines and the overdue reminder only look right for a few days.
- To reseed, delete the demo user first, because the script exits if the account exists. This also
  deletes the account's records:

  ```bash
  docker compose exec db psql -U careerlab -d careerlab \
    -c "DELETE FROM users WHERE email = 'demo@example.com'"
  ```

  If you changed `POSTGRES_USER` in `.env`, use that name instead of `careerlab`.
- Do not show the `.env` file or the password you chose.
