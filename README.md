# agent-three-ways

Same factory-floor task built three ways (MCP tools, Agent Skill, agent-written code), measured on context, cost and correctness.

Built for self-study and interview prep, not for production use.

## In English

Built as an answer to an FDE interview question: show the same task through MCP, a Skill and code execution, and explain what changes in context, cost and control. The task is a factory-floor analyst on top of a read-only MCP server. All three approaches call the same server with the same masking and audit log, so the only difference is what passes through the model. A 15-question eval (Hebrew and English) grades the answers, and every token count comes from the Claude API's `count_tokens` endpoint.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.svg">
  <img alt="Three approaches, one MCP server. MCP tools put every tool definition and result in the context; the Skill loads its instructions on demand and only script output; agent-written code sees only the wrappers it opens and its stdout." src="docs/architecture-light.svg" width="100%">
</picture>

- **MCP tools:** every tool definition and every tool result enters the context. Simplest to audit and approve, and expensive when a tool returns rows instead of a summary.
- **Agent Skill:** only the name and description are always loaded. The SKILL.md body loads when it is needed, references only when they are required, and scripts run without their source entering the context. Cheapest here, but someone has to write the scripts first.
- **Agent-written code:** the model reads only the wrappers it needs, writes code, and the data stays inside the process. Only stdout comes back. Flexible, but it takes more model calls and needs a real sandbox.

Live run on Claude Opus 5.5 (28 Nov 2026, after fixing the eval set): 45/45 for each approach.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="report/live_by_approach-dark.png">
  <img alt="Live run: context at the largest call 12,072 / 2,137 / 4,585 tokens, model calls 2.7 / 3.1 / 6.4, cost per question $0.089 / $0.021 / $0.053 for MCP tools / Agent Skill / agent-written code." src="report/live_by_approach-light.png" width="640">
</picture>

| | MCP tools | Agent Skill | Agent-written code |
|---|---:|---:|---:|
| context at the largest call, avg | 12,072 | 2,137 | 4,585 |
| model calls per question, avg | 2.7 | 3.1 | 6.4 |
| cost per question | $0.089 | $0.021 | $0.053 |

The first live run scored 37/45, and none of its 8 failures had a wrong number. Three came from an ambiguous question ("open orders"), five from the grader or the question spec. I fixed the set and the grader, added tests, and ran it again. Both runs are kept in `report/`.

Held-out run (29 Nov 2026): to check that 45/45 was not the result of tuning the set to the model, I wrote 10 new questions and committed them before any run on them (`tasks/specs_holdout.yaml`, commit c31e972). They are the same four tasks with new dates, machines and wording. Score: 28/30 for $1.70. Agent Skill got 10/10, agent-written code 10/10, MCP tools 8/10. Both misses are the open-orders count in h01 and h02. The model rebuilt the state on the as_of date, while the ground truth counts current status. The question wording allows both readings. The score stays as is, and a fix gets a new set.

Limits: the data is synthetic (8 CNC machines, 86 days), two runs are not statistics, and the `run_python` subprocess is not a real sandbox.

A step-by-step walkthrough of what enters the context, with exact numbers, is in [docs/HOW_CONTEXT_WORKS.md](docs/HOW_CONTEXT_WORKS.md) (Hebrew). The rest of this README is in Hebrew.

---

אותה משימת ייצור, בשלוש דרכים: MCP tools, Agent Skill וקוד שהמודל כותב. מדוד, עם סט eval, ועם הסבר מה נכנס ל-context של המודל ומתי.

הפרויקט נבנה כתשובה לשאלה מראיון FDE: "תראה לי את אותה משימה דרך MCP, דרך Skill ודרך code execution. מה ההבדל ב-context, בעלות ובבקרה?"

## התשובה בשורה אחת לכל גישה

- **MCP tools**: כל הגדרות הכלים וכל תוצאה נכנסות ל-context. הכי פשוט, הכי קל לבקר ולאשר, ויקר כשכלי מחזיר שורות במקום סיכום.
- **Agent Skill**: רק name ו-description תמיד בפנים. גוף ה-SKILL.md נטען כשצריך, ה-references רק כשהם נדרשים, והסקריפטים רצים בלי שהקוד שלהם נכנס. הכי זול כאן, אבל מישהו צריך לכתוב את הסקריפטים מראש.
- **Agent-written code**: המודל קורא רק את ה-wrappers שהוא צריך, כותב קוד, והנתונים זורמים בתוך התהליך. רק ה-stdout חוזר. גמיש, אבל עוד סבבים ודורש sandbox אמיתי.

ההסבר המלא, צעד אחרי צעד: [docs/HOW_CONTEXT_WORKS.md](docs/HOW_CONTEXT_WORKS.md).

## ריצה חיה מול המודל (28.11.2026)

אותן 15 שאלות, הפעם Claude עצמו בחר כלים, כתב קוד וענה. `claude-opus-5-5`, adaptive thinking. היו שתי ריצות. הראשונה קיבלה 37/45, וכל הכישלונות שלה היו בעיות בסט עצמו (פירוט למטה). אחרי התיקון, הריצה השנייה:

| | A. MCP tools | B. Agent Skill | C. Agent-written code |
|---|---:|---:|---:|
| עוברות את ה-grader | 15/15 | 15/15 | 15/15 |
| סבבים, ממוצע | 2.7 | 3.1 | 6.4 |
| context בקריאה הגדולה, ממוצע | 12,072 | 2,137 | 4,585 |
| סכום input לשאלה, ממוצע | 23,380 | 5,024 | 17,792 |
| עלות בפועל לשאלה | $0.089 | $0.021 | $0.053 |

עלות כוללת: $2.46. התוצאות: `report/results-live-2.json`. אותו סדר כמו ב-offline ובריצה הראשונה: Skill הכי זול, MCP מכניס הכי הרבה ל-context, וקוד דורש הכי הרבה סבבים.

מה תוקן לפני הריצה:
- השאלות q01 עד q05 מגדירות עכשיו במפורש "פתוחה": כל הזמנה שלא הושלמה, בכל סטטוס.
- `ids_in_order` בודק שאפשר לקרוא את המזהים בסדר הנכון, ולא רק לפי האזכור הראשון. רשימה בסדר שגוי עדיין נכשלת, ויש לזה בדיקה.
- ה-grader קורא מספרים קטנים במילים ("Three", "שלושה"). "אף אחד" לא נספר כ-1.
- המספר "מתחת לנקודת ההזמנה" נבדק רק ב-q11, שבה השאלה מבקשת אותו (`asks_below_rop` ב-`tasks/specs.yaml`).

התשובות של הריצה הראשונה, בבדיקה חוזרת עם ה-grader המתוקן, מקבלות 42/45. שלושת הנותרים הם שאלות ה"פתוחות", שאפשר לבדוק רק בריצה חדשה.

<details>
<summary>הריצה הראשונה: 37/45, $2.29, וניתוח 8 הכישלונות</summary>

אותן 15 שאלות, הפעם Claude עצמו בחר כלים, כתב קוד וענה. `claude-opus-5-5`, adaptive thinking. עלות כוללת: $2.29 (ההערכה מראש הייתה $6.29). התוצאות המלאות: `report/results-live.json`.

| | A. MCP tools | B. Agent Skill | C. Agent-written code |
|---|---:|---:|---:|
| עוברות את ה-grader | 11/15 | 15/15 | 11/15 |
| סבבים, ממוצע | 2.7 | 3.0 | 6.6 |
| context בקריאה הגדולה, ממוצע | 9,480 | 2,015 | 4,608 |
| סכום input לשאלה, ממוצע | 20,617 | 4,743 | 18,827 |
| עלות בפועל לשאלה | $0.076 | $0.019 | $0.058 |

בדקתי ביד את 8 הכישלונות. באף אחד מהם אין מספר שגוי:

- **3 ב-MCP (q01, q03, q05): השאלה דו-משמעית.** "הזמנות פתוחות" נספרו כסטטוס "פתוח" בלבד (3 ו-1), וה-ground truth סופר כל הזמנה שלא הושלמה (22 ו-12). המודל ציין בעצמו את שתי הקריאות. בגישת הקוד המודל נתן את שתיהן, ולכן עבר.
- **2 בקוד (q03, q05): באג ב-grader.** הדירוג והמספרים נכונים, אבל משפט הפתיחה מזכיר את המכונות לפי קו, ו-`ids_in_order` בודק את סדר האזכור הראשון.
- **3 במלאי (q10 ב-MCP ובקוד, q11 בקוד): ה-grader מצפה למספר שהשאלה לא ביקשה.** השאלה היא אילו חומרים ייגמרו לפני משלוח (2, וכולם ענו נכון). ה-grader בודק גם "3 מתחת לנקודת ההזמנה", וב-q11 המודל כתב "Three" במילים.

מה זה אומר: ה-eval תפס בעיות בסט עצמו, לא רק במודל. הציון של הריצה הראשונה נשאר 37/45. לא שיניתי אותו בדיעבד.

</details>

## סט held-out: 10 שאלות חדשות (29.11.2026)

45/45 הגיע אחרי שתיקנתי את הסט לפי התשובות של הריצה הראשונה. כדי לבדוק שהציון לא נבע מהתאמת הסט למודל, כתבתי 10 שאלות חדשות ונעלתי אותן ב-commit לפני כל ריצה עליהן (`tasks/specs_holdout.yaml`, commit c31e972). אותן ארבע משימות, עם תאריכים, מכונות וניסוח חדשים. הכלל נכתב בראש הקובץ: התוצאה מדווחת כמו שהיא, ותיקון הוא סט חדש, לא עריכה של הסט הזה.

| | A. MCP tools | B. Agent Skill | C. Agent-written code |
|---|---:|---:|---:|
| עוברות את ה-grader | 8/10 | 10/10 | 10/10 |
| סבבים, ממוצע | 2.9 | 3.3 | 6.5 |
| context בקריאה הגדולה, ממוצע | 11,775 | 2,294 | 4,069 |
| סכום input לשאלה, ממוצע | 26,531 | 5,693 | 15,902 |
| עלות בפועל לשאלה | $0.092 | $0.024 | $0.054 |

עלות כוללת: $1.70 (ההערכה מראש הייתה $4.10). התוצאות: `report/results-live-holdout.json`. סדר הגישות זהה לשתי הריצות הקודמות.

שני הכישלונות (h01 ו-h02, שניהם ב-MCP) הם באותה בדיקה: מספר ההזמנות הפתוחות לפי קו. הדירוג, הדקות וההזמנות באיחור נכונים. ה-ground truth סופר "פתוחה" לפי הסטטוס הנוכחי (22 בקו A, 12 בקו B), בלי תלות ב-as_of. המודל שחזר את המצב בתאריך ה-as_of לפי תאריכי יצירה והשלמה, וב-h01 גם כתב בעצמו שהטבלה שומרת רק סטטוס נוכחי. הניסוח "as of ... how many open" מאפשר את שתי הקריאות, כך שזו עמימות בסט ולא רק טעות של המודל.

עוד דבר שמצאתי: ב-h02 הבדיקה "line A open = 22" עברה במקרה. 22 הוא מספר ההזמנות בסטטוס "בייצור" בכל המפעל. זו בדיוק המגבלה של ה-grader שמתוארת למטה.

## תוצאות (offline, טוקנים נספרו ב-API)

15 שאלות לכל גישה, 4 משפחות משימה, עברית ואנגלית. מסלולי ייחוס רצו offline דרך הכלים האמיתיים, ולא נקרא אף מודל. הטוקנים נספרו במדויק עם `messages.count_tokens` של `claude-opus-5-5` (endpoint חינמי). ה-output לא כולל thinking, שהרצת live תוסיף.

| | A. MCP tools | B. Agent Skill | C. Agent-written code |
|---|---:|---:|---:|
| תשובות ייחוס שעוברות את ה-grader | 15/15 | 15/15 | 15/15 |
| סבבים (קריאות למודל), ממוצע | 2.7 | 3.0 | 4.0 |
| context בקריאה הגדולה, ממוצע | 12,968 | 1,607 | 1,773 |
| context בקריאה הגדולה, שיא | 29,214 | 1,932 | 2,771 |
| סכום input על כל הקריאות, ממוצע | 20,697 | 3,689 | 4,378 |
| עלות משוערת לשאלה, בלי cache | $0.090 | $0.019 | $0.028 |
| תוצאות כלים שעובדו מחוץ ל-context, ממוצע | אין, הכול נכנס | 8,870 | 8,870 |
| רשומות audit בשרת (15 שאלות) | 70 | 70 | 70 |

שלוש הגישות עושות את אותן 70 קריאות לאותו שרת, עם אותו מיסוך ואותו audit. ההבדל הוא רק מה עובר דרך המודל. הטבלה המלאה, כולל פירוק לפי משפחת משימה: [report/RESULTS.md](report/RESULTS.md).

הגרף של מסלולי הייחוס: [report/context_by_approach.png](report/context_by_approach.png).

## מה יש פה

```
tasks/specs.yaml          15 השאלות (טקסט ופרמטרים)
tasks/family.py           ההגדרות ופתרון ground truth ישירות מהנתונים
evals/make_ground_truth.py  מחשב ground truth דטרמיניסטי וכותב evals/questions.yaml
evals/grade.py            בודק תשובה חופשית בעברית או באנגלית: מזהים, מספרים עם סבולת, מונחים
approaches/mcp_tools/     A: כלי השרת מ-list_tools, הרצה in-process דרך call_tool
approaches/skill/         B: read_file ו-run_script, טעינה הדרגתית שאפשר לספור
skills/factory-analyst/   ה-Skill עצמו: SKILL.md, references/, scripts/
approaches/code_exec/     C: list_dir, read_file, run_python ו-wrappers שנוצרו מהשרת
common/runner.py          לולאת כלים ידנית אחת לכל הגישות (עד 12 סבבים) ומדידה
run.py                    offline (ברירת מחדל) או live
report/                   results.json, RESULTS.md, context_by_approach.png
```

השרת הוא [factory-floor-mcp](https://github.com/E37dey/factory-floor-mcp) (FastMCP, קריאה בלבד, 10 כלים, מיסוך ו-audit). הוא מותקן כ-editable ולא משתנה מכאן. `common/tokens.py`, `common/factory.py` ו-`approaches/code_exec/gen_wrappers.py` הועתקו מ-agent-internals-lab והותאמו. יש הערה בראש כל קובץ.

## הרצה offline (חינם, בלי מפתח)

PowerShell, מתוך תיקיית הפרויקט. שרת ה-MCP צריך לשבת בתיקייה שליד:

```powershell
git clone https://github.com/E37dey/factory-floor-mcp ..\factory-floor-mcp
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pip install -e ..\factory-floor-mcp

.venv\Scripts\python evals\make_ground_truth.py
.venv\Scripts\python run.py --mode offline --tokens estimate
.venv\Scripts\python report\make_report.py
.venv\Scripts\python -m pytest
```

`--tokens auto` (ברירת המחדל) מנסה קודם את `messages.count_tokens`, שהוא endpoint חינמי. אם אין credentials הוא עובר להערכה ומסמן `~`. `--tokens estimate` לא נוגע ברשת בכלל.

דרך קצרה לספירה מדויקת: שומרים את המפתח לבד בשורה בקובץ `.env` (שנמצא ב-.gitignore) ומריצים `count-tokens.ps1`. הסקריפט טוען את המפתח לחלון הנוכחי בלבד, מריץ `run.py --mode offline --tokens auto` ושומר log ב-`runs\token-check.log`, בלי המפתח.

## הרצה live (בתשלום)

```powershell
$env:ANTHROPIC_API_KEY = "..."   # או ant auth login
.venv\Scripts\python run.py --mode live --i-accept-cost --max-usd 5
```

בלי `--i-accept-cost` הסקריפט מסרב. בלי credentials הוא מסרב. לפני ההרצה הוא עושה קריאות `count_tokens` חינמיות, מדפיס הערכת עלות, ועוצר אם היא מעל `--max-usd`. המודל: `claude-opus-5-5` עם adaptive thinking, בלי `budget_tokens`, בלי `temperature`, ובלי `tool_choice` מאולץ. הוא מטפל ב-`stop_reason` של `tool_use`, `end_turn`, `pause_turn`, `max_tokens` ו-`refusal` (כולל `stop_details`). התוצאות נשמרות ב-`report/results-live.json` ולא דורסות את ה-offline. המחירים בקובץ `config.py` עם תאריך.

דרך קצרה: `run-live.ps1` טוען את המפתח מ-`.env` לחלון הנוכחי בלבד. בלי פרמטרים הוא רק מדפיס הערכת עלות ועוצר (חינם). עם `-Run -MaxUsd 7` הוא מריץ בתשלום. עם `-Set holdout` הוא מריץ את 10 שאלות ה-held-out. ה-log נשמר ב-`runs\live.log`. לא להריץ שני חלונות במקביל: הם כותבים לאותו log, והשני נכשל.

## מגבלות, בכנות

- הנתונים סינתטיים: קובץ דוגמה של 8 מכונות ו-86 ימים. בנתונים אמיתיים הפער לטובת קוד ו-Skill יגדל, כי התוצאות גדולות יותר.
- הטוקנים נספרו ב-API, אבל על מסלולי ייחוס ולא על מה שמודל באמת עושה. ב-MCP הספירה האמיתית גבוהה בכ-60% מההערכה הקודמת (len/3.5), כי התוצאות שלו מלאות בעברית.
- מצב live רץ שלוש פעמים: פעמיים על 15 השאלות (28.11.2026, $2.29 ו-$2.46) ופעם אחת על סט ה-held-out (29.11.2026, $1.70). כל שאלה רצה פעם אחת בכל ריצה, וזו לא סטטיסטיקה: התוצאה יכולה להשתנות בין ריצות. בין שתי הריצות הראשונות שיניתי את הסט, אז הן לא חזרה על אותה בדיקה. סט ה-held-out בודק ניסוחים ופרמטרים חדשים, לא משימות חדשות.
- ה-offline מריץ מסלולי ייחוס שכתבתי, לא את Claude. 15/15 מוכיח שהכלים, המסלולים וה-grader נכונים. הוא לא אומר כמה פעמים Claude עצמו יענה נכון.
- ה-output לא כולל thinking. בהרצה אמיתית ה-output וה-latency יהיו גבוהים יותר.
- ה-subprocess של `run_python` הוא לא sandbox. הוא חוסם רשת ומסנן משתני סביבה ב-best effort בלבד. בפרודקשן: anthropics/sandbox-runtime, container או E2B.
- ה-grader בודק שמספר מופיע איפשהו בתשובה. תשובה שגויה שבמקרה מכילה את המספר הנכון תעבור את הבדיקה הזו (אבל צריכה לעבור גם את כל השאר).
