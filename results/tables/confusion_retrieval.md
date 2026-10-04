| expected                           | chosen_instead              |   count | known_near_duplicate   |
|:-----------------------------------|:----------------------------|--------:|:-----------------------|
| timetable.find_free_slots          | gcal.find_free_time         |       1 | False                  |
| timetable.get_faculty_office_hours | gdrive.share_file           |       1 | False                  |
| timetable.schedule_calendar_event  | venues.create_venue_booking |       1 | False                  |
| notes.search_notes                 | maps.get_traffic_info       |       1 | False                  |
| notes.create_note                  | planner.reopen_task         |       1 | False                  |
| notes.list_notes                   | notes.search_notes          |       1 | False                  |
| tasks.create_task                  | tasks.set_reminder          |       1 | False                  |
| tasks.list_tasks                   | tasks.get_tasks_due         |       1 | True                   |
| tasks.complete_task                | docsreview.suggest_edits    |       1 | False                  |
| tasks.update_task                  | tasks.get_tasks_due         |       1 | False                  |
| tasks.set_reminder                 | tools.get_current_time      |       1 | False                  |
| utility.get_weather_forecast       | owm.get_current_conditions  |       1 | False                  |
| utility.get_air_quality            | envdata.get_pollen_count    |       1 | True                   |
| utility.get_sunrise_sunset         | tools.get_current_time      |       1 | False                  |
| utility.get_exchange_rate          | utility.convert_currency    |       1 | True                   |