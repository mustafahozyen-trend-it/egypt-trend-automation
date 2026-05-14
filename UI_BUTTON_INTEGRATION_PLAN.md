# UI Button Integration Execution Plan
## Egypt Trend Automation - Streamlit Control Panel

---

## Objective

ربط كل أزرار الواجهة بالـ backend الحقيقي، وإظهار الأزرار حسب حالة جاهزيتها بدل عرض أزرار غير شغالة.

---

## Current Working Buttons

Class: WorkingButtons

Objects:
- RunProduction
- RunDryRun
- Refresh
- ApproveOutput
- RejectOutput
- ExportClientReport
- OpenRunFolder

Status:
Ready and visible in UI.

---

## Phase 1 - Show Reliable Controls Now

Goal:
إظهار الأزرار اللي شغالة فعلًا بدون أي backend جديد.

ButtonsToShow:
- Run Production
- Run Dry Run
- Validate System
- Run Tests
- Approve Output
- Reject Output
- Export Client Report
- Open Run Folder
- Open Image Folder
- Open Video Folder
- Refresh

RequiredChanges:
- Add Validate System button.
- Add Run Tests button.
- Add Open Image Folder button.
- Add Open Video Folder button.
- Keep Generate Image / Generate Video hidden for now.

BackendStatus:
No new backend commands required.

---

## Phase 2 - Add Backend Commands To main.py

Goal:
تجهيز أوامر CLI حقيقية للأزرار اللي لسه مش متوصلة.

CommandsToAdd:

1. generate-image
Purpose:
تشغيل image generation على آخر output أو آخر run.

ExpectedCommand:
python main.py generate-image

ExpectedOutput:
artifacts/runs/<run_id>/image/final.png

---

2. generate-video
Purpose:
تشغيل video generation أو video attempt على آخر video prompt.

ExpectedCommand:
python main.py generate-video

ExpectedOutput:
artifacts/runs/<run_id>/video/video_attempts.json
or
artifacts/runs/<run_id>/video/final.mp4

---

3. telegram-review
Purpose:
إرسال output للمراجعة على Telegram عند تفعيل Telegram config.

ExpectedCommand:
python main.py telegram-review

ExpectedOutput:
Telegram preview message
and/or
artifacts/runs/<run_id>/telegram_review.json

---

4. publish-approved
Purpose:
نشر آخر output معتمد فقط.

ExpectedCommand:
python main.py publish-approved

Condition:
review_state.status == approved

ExpectedOutput:
artifacts/runs/<run_id>/publish_result.json

---

## Phase 3 - Enable Future Buttons In UI

After adding backend commands, enable these buttons:

- Generate Image
- Generate Video
- Send To Telegram Review
- Publish Approved Output

VisibilityRule:
Show button only if backend command exists in main.py.

DisabledState:
If command missing, show button as disabled or show under Future Controls section.

---

## Phase 4 - Add Button Health Checker

Goal:
الواجهة تعرف تلقائيًا هل الأمر موجود في main.py أم لا.

Logic:
- Read main.py
- Search for command name
- If command exists: show active button
- If missing: show disabled/future item

CommandsToDetect:
- run
- dry-run
- generate-image
- generate-video
- telegram-review
- publish-approved

---

## Phase 5 - Final UI Layout

Class: StreamlitControlPanel

Sidebar:
- Run Production
- Run Dry Run
- Validate System
- Run Tests
- Refresh

Main Actions:
- Approve Output
- Reject Output
- Export Client Report
- Open Run Folder

Media Actions:
- Open Image Folder
- Open Video Folder
- Generate Image
- Generate Video

Publishing Actions:
- Send To Telegram Review
- Publish Approved Output

Maintenance:
- Rebuild Report
- Delete Selected Run
- View Logs

---

## Priority Order

Step 1:
Add reliable buttons only.

Step 2:
Add Validate System and Run Tests.

Step 3:
Add Open Image Folder and Open Video Folder.

Step 4:
Add generate-image command in main.py.

Step 5:
Add generate-video command in main.py.

Step 6:
Add telegram-review command.

Step 7:
Add publish-approved command.

Step 8:
Enable all buttons dynamically.

---

## Completion Definition

The UI is considered fully connected when:

- Every visible button has a real backend action.
- No fake buttons appear active.
- Production run can be triggered from UI.
- Output can be reviewed from UI.
- Reports can be exported from UI.
- Media folders can be opened from UI.
- Image/video generation buttons only appear when backend commands exist.
- Approved content can be published only after approval.

---

## Current Recommended Next Action

Implement Phase 1 now:
- Validate System
- Run Tests
- Open Image Folder
- Open Video Folder

Then implement backend commands one by one.

