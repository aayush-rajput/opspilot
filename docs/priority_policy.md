# Priority policy (draft, edit to match your own judgement)

The most severe matching rule wins.

| Level | Rule |
|---|---|
| Critical | Service, application, database or production down; business stopped; customers blocked; outage; 100 or more people affected |
| High | 10-99 people; whole team, office, branch, floor or department; everyone; possible security incident |
| Medium | 2-9 people; a few or several colleagues; repeating fault; deadline; workaround in use |
| Low | One person; not urgent; minor; happened once |

If nothing matches, the level is **medium** and the ticket is flagged "impact not stated".

Known limits: only simple negation ("production is not down") is handled, numbers written
as words are ignored, and unusual wording is missed.
