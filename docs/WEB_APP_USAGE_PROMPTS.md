# Smart Life Planner Web App - Feature Prompts & Walkthrough

This guide contains **real user prompts** you can use to exercise every feature in the Flask web app (`python main.py --web`). For each prompt, it tells you **where to go**, **what to click/fill**, and **what outcome to expect**.

> **Notes**
> - The web UI and CLI share the same Python services, JSON records, and PDF/report logic.
> - Destination costs are **illustrative estimates**.
> - Destructive actions use browser confirmation dialogs.
> - Generated PDFs are saved in `reports/` and tracked in `data/reports.json`.

---

## 1. Launch and Navigate the Workspace

### Prompt 1: Open the app and understand the workspace
**Prompt:** "Open Smart Life Planner in my browser and show me the main dashboard."

**Where to go / what to click:**
1. Run `python main.py --web`.
2. Open `http://127.0.0.1:5000` (or the port you configured).
3. You land on **Dashboard** (sidebar: **Workspace > Dashboard**).

**Expected outcome:**
- The top bar shows breadcrumb `Workspace / Dashboard`.
- The dashboard shows the current-month focus card, 4 stat cards (Saved trips, Saved budgets, Actual spending, Remaining balance), **Open a module** shortcuts, and **Recent changes**.
- If no budget exists for the current month, the focus card shows "no budget" guidance; stat cards still show saved counts.

### Prompt 2: Use sidebar/topbar navigation
**Prompt:** "Take me to the Trip Planner, then Budget Manager, then Reports, then Developer page."

**Where to go / what to click:**
1. Click **Trip planner** in the left rail (or **New trip** in the top bar).
2. Click **Budget manager** in the rail (or **Open budget** in the top bar).
3. Click **Previous reports** in the rail.
4. Click **Developer** in the rail.

**Expected outcome:**
- The active view changes without leaving the page.
- The breadcrumb/current view label updates (Dashboard / Trip planner / Budget manager / Previous reports / Developer).
- The selected rail item is highlighted; the last selected view is remembered in browser `localStorage`.

### Prompt 3: Use dashboard shortcuts
**Prompt:** "From the dashboard, quickly open the budget module."

**Where to go / what to click:**
1. Go to **Dashboard**.
2. In **Open a module**, click **Open the budget** (or **Plan a trip** / **Open reports** / **Meet the builder**).

**Expected outcome:**
- You are taken directly to the selected module.
- The same result as using sidebar navigation.

---

## 2. Trip Planner - Estimate, Compare, Save

### Prompt 4: Estimate a Pakistan trip
**Prompt:** "Estimate a 5-day, 4-night trip for 2 travellers from Islamabad to Hunza with a PKR 500,000 budget, Standard travel, Shared transport, and Guesthouse accommodation."

**Where to go / what to click:**
1. Go to **Trip planner**.
2. In **Trip details**, fill:
   - **Available budget (PKR):** `500000`
   - **Travellers:** `2`
   - **Departure city:** `Islamabad`
   - **Days:** `5`
   - **Nights:** `4`
   - **Travel category:** `Standard` (or available option)
   - **Destination type:** select the type that includes Hunza (e.g., Mountains)
   - **Destination:** `Hunza`
   - **Transportation:** `Shared`
   - **Accommodation:** `Guesthouse`
3. Click **Estimate**.

**Expected outcome:**
- Status shows: "Estimate calculated. Nothing has been saved yet."
- **Estimate** panel shows cost breakdown, emergency allowance, total, cost per person, remaining/shortage, and feasibility badge (`Within Budget`, `Exactly Within Budget`, or `Over Budget`).
- **Itinerary** panel shows a day-by-day plan.
- No trip is saved yet; saving requires explicit confirmation.

### Prompt 5: Calculate cheaper alternatives for an over-budget trip
**Prompt:** "My trip is too expensive. Show me cheaper alternatives that fit my budget."

**Where to go / what to click:**
1. In **Trip planner**, enter a plan likely to be over budget (for example, high-cost destination, more travellers, or lower budget).
2. Click **Estimate** to confirm it is over budget.
3. Click **Calculate alternatives**.

**Expected outcome:**
- The **Comparable plans** / alternatives panel updates.
- If feasible alternatives exist, you see a comparison table with changed fields, preserved fields, total cost, remaining budget, and feasibility.
- Status/messages explain whether alternatives fit, how many were evaluated, or if budget increase is needed.
- Alternatives are calculated by the Python optimizer using the same cost engine, including emergency allowance.

### Prompt 6: Save a confirmed trip
**Prompt:** "Save this trip plan after I confirm it."

**Where to go / what to click:**
1. After a successful **Estimate**, review the estimate and itinerary.
2. Click **Confirm & save trip**.
3. In the browser confirmation dialog, click **OK**.

**Expected outcome:**
- A confirmation dialog shows destination and total cost.
- After confirming, status shows "Trip saved: ..." with the trip ID.
- The trip appears in **Saved trips** table with destination, travellers, category, total, feasibility, and actions.
- Dashboard/reports data can reflect the new saved trip.

### Prompt 7: Edit a saved trip safely (preview then confirm)
**Prompt:** "Change my saved trip to 3 travellers and update it only after I review the changes."

**Where to go / what to click:**
1. In **Saved trips**, find the trip and click **Edit**.
2. The form loads the trip values; **Confirm & save trip** becomes **Preview changes** and **Cancel edit** appears.
3. Change **Travellers** to `3` (or any field).
4. Click **Preview changes**.
5. Review the before/after comparison shown above the form.
6. Click **Confirm changes** to apply, or **Cancel edit** to discard.

**Expected outcome:**
- Clicking **Edit** loads draft data and shows status: "Editing draft loaded. Changes are not saved until confirmed."
- Clicking **Preview changes** shows before/after comparison and status asking you to confirm or cancel.
- **Confirm changes** updates the saved trip and shows "Confirmed trip updated." The original is unchanged until confirmed.
- **Cancel edit** restores normal mode and shows "Edit cancelled. Saved trip unchanged."

### Prompt 8: Generate a trip PDF report
**Prompt:** "Generate a PDF report for my saved trip."

**Where to go / what to click:**
1. Go to **Trip planner > Saved trips**.
2. Click **PDF** on the trip you want.

**Expected outcome:**
- Status shows "Report generated: ..." with a filename.
- A PDF is created in `reports/` and metadata is added to report history.
- The report becomes available in **Previous reports** for download.

### Prompt 9: Delete a saved trip
**Prompt:** "Delete a trip I no longer need."

**Where to go / what to click:**
1. In **Trip planner > Saved trips**, click **Delete** on the trip.
2. Confirm the browser dialog: "Delete this trip permanently?"

**Expected outcome:**
- After confirmation, the trip is removed from saved trips.
- Status shows "Trip deleted."
- Cancelling the dialog leaves the trip unchanged.

---

## 3. Budget Manager - Create, Plan, Track, Confirm

### Prompt 10: Create a monthly budget
**Prompt:** "Create a Home & Kitchen budget for 2026-12 with PKR 120,000 available."

**Where to go / what to click:**
1. Go to **Budget manager**.
2. In **Create monthly budget**, enter:
   - **Month (YYYY-MM):** `2026-12`
   - **Budget type:** `Home & Kitchen` (or another available type)
   - **Available amount (PKR):** `120000`
3. Click **Create budget**.

**Expected outcome:**
- Status shows budget created/loaded.
- The budget appears in **Select budget** and **Budget history**.
- Default categories for the selected budget type are created.
- Summary, categories, and expenses panels become active for that budget.

### Prompt 11: Select a different saved budget
**Prompt:** "Switch to another saved monthly budget."

**Where to go / what to click:**
1. In **Budget manager**, use the **Saved budgets** dropdown.
2. Select another budget.

**Expected outcome:**
- The selected budget loads.
- Categories, expenses, summary, and status update to that budget.
- Status indicates which budget/month was loaded.

### Prompt 12: Add a budget category
**Prompt:** "Add a Groceries category with PKR 30,000 planned."

**Where to go / what to click:**
1. Select a budget.
2. In **Categories**, fill:
   - **Category name:** `Groceries`
   - **Planned amount (PKR):** `30000`
   - Leave **Savings transfer** unchecked unless it is a savings category.
3. Click **Add category**.

**Expected outcome:**
- Status shows "Category added."
- The category appears in the category table with planned/actual/difference/type.
- Expense category dropdown includes the active category.

### Prompt 13: Add a savings-transfer category
**Prompt:** "Add a Savings category for PKR 15,000 and mark it as a savings transfer."

**Where to go / what to click:**
1. In **Categories**, enter **Category name:** `Savings`.
2. Set **Planned amount (PKR):** `15000`.
3. Check **Savings transfer**.
4. Click **Add category**.

**Expected outcome:**
- Category is added with type shown as "Savings transfer".
- Budget summary savings calculations include savings-transfer handling according to backend rules.

### Prompt 14: Edit a category
**Prompt:** "Rename my Groceries category and increase its planned amount."

**Where to go / what to click:**
1. In the category table, click **Edit** on the category.
2. Update **Category name** and/or **Planned amount (PKR)**.
3. Click **Update category** (or **Cancel edit** to stop).

**Expected outcome:**
- Form populates with existing category values.
- After updating, status shows "Category updated." and table/summary refresh.
- Cancel edit clears edit mode without saving.

### Prompt 15: Archive a category
**Prompt:** "Archive a category but keep its expense history."

**Where to go / what to click:**
1. In the category table, click **Archive**.
2. Confirm the dialog.

**Expected outcome:**
- Category is archived/inactive but expense history is retained.
- It may appear as archived depending on UI state; active expense selection should exclude inactive categories.
- Summary/history remains consistent with backend rules.

### Prompt 16: Delete a category with reassignment
**Prompt:** "Delete a category and move its expenses to another category."

**Where to go / what to click:**
1. In the category table, click **Delete** on a category that has expenses.
2. Confirm deletion.
3. When prompted, enter the target category ID to reassign expenses to (or leave blank only when appropriate).

**Expected outcome:**
- If reassignment is valid, category is removed and expenses move to the target category.
- If reassignment is missing/invalid, an error status is shown and data remains safe.
- Category with expenses cannot be silently lost; reassignment/archive rules are enforced.

### Prompt 17: Add an expense
**Prompt:** "Log a PKR 12,000 grocery expense for 2026-12-05."

**Where to go / what to click:**
1. Select a budget and ensure it has an active category.
2. In **Expenses**, fill:
   - **Category:** `Groceries`
   - **Description:** `Grocery run`
   - **Amount (PKR):** `12000`
   - **Date:** `2026-12-05`
3. Click **Add expense**.

**Expected outcome:**
- Status shows "Expense added."
- Expense appears in the expenses table.
- Monthly summary updates actual spending, remaining cash, meters, and overspending flags.

### Prompt 18: Edit an expense
**Prompt:** "Fix an expense amount I entered incorrectly."

**Where to go / what to click:**
1. In the expenses table, click **Edit**.
2. Change amount/description/category/date.
3. Click **Update expense** (or **Cancel edit**).

**Expected outcome:**
- Form loads the expense values and enters edit mode.
- Saving updates the expense and refreshes summary.
- Cancel edit leaves the original expense unchanged.

### Prompt 19: Delete an expense
**Prompt:** "Remove an expense that was added by mistake."

**Where to go / what to click:**
1. In the expenses table, click **Delete**.
2. Confirm "Delete this expense?"

**Expected outcome:**
- Expense is removed after confirmation.
- Summary and category actuals recalculate.

### Prompt 20: Review monthly budget summary
**Prompt:** "Show me whether I'm over budget and how much I have left this month."

**Where to go / what to click:**
1. Select the budget in **Budget manager**.
2. Review **Monthly summary**.

**Expected outcome:**
- You see Available, Planned, Actual, Unallocated, Remaining, and Savings.
- Meters show planned/actual/savings against available amount.
- Flags show overall overspending, over-allocation, and overspent categories when applicable.

### Prompt 21: Confirm a budget for reporting
**Prompt:** "Confirm this monthly budget so I can generate its report."

**Where to go / what to click:**
1. Select the budget.
2. Click **Confirm for report**.
3. If prompted/required by state, confirm the action.

**Expected outcome:**
- Status shows "Budget confirmed for reporting."
- Budget status becomes confirmed (visible in budget selection/history).
- The budget is ready for report generation; confirmation is required before/with PDF generation flow.

### Prompt 22: Generate a monthly budget PDF
**Prompt:** "Generate a PDF for my monthly budget."

**Where to go / what to click:**
1. Select the budget.
2. Click **Generate monthly PDF**.
3. If the budget is not confirmed, accept the confirmation dialog: "This budget is not confirmed. Confirm it now and generate the PDF?"

**Expected outcome:**
- If unconfirmed, the app confirms it first (after your approval), then generates the PDF.
- Status shows "Report generated: ..." with filename.
- Report appears in **Previous reports** and is downloadable.

### Prompt 23: Delete a budget
**Prompt:** "Delete an old monthly budget and all its expenses."

**Where to go / what to click:**
1. Select the budget.
2. Click **Delete budget**.
3. Confirm "Delete this budget and all its expenses?"

**Expected outcome:**
- Budget and its expense records are removed after confirmation.
- Status shows "Budget deleted."
- Budget selection/history/summary refresh.

---

## 4. Reports - View, Refresh, Download

### Prompt 24: View previous reports
**Prompt:** "Show me all previously generated reports."

**Where to go / what to click:**
1. Go to **Previous reports** from the sidebar, top bar, or dashboard shortcut.

**Expected outcome:**
- The report archive lists generated trip and budget reports.
- Each card shows report type, generated date, title/facts, filename, and a **Download PDF** button when file is available.

### Prompt 25: Refresh the report archive
**Prompt:** "Refresh the reports list after generating a new report."

**Where to go / what to click:**
1. In **Previous reports**, click **Refresh**.

**Expected outcome:**
- The list reloads from `/api/reports`.
- Newly generated reports appear; missing files show a "File missing" badge.

### Prompt 26: Download a report PDF
**Prompt:** "Download the latest trip report PDF."

**Where to go / what to click:**
1. In **Previous reports**, find the report card.
2. Click **Download PDF**.

**Expected outcome:**
- Browser downloads the existing PDF from `/api/reports/<id>/download`.
- If the metadata exists but file is missing, UI shows **File missing** instead of a download link.

---

## 5. Developer / Profile / Local Info

### Prompt 27: View developer information
**Prompt:** "Who built this app and what stack does it use?"

**Where to go / what to click:**
1. Go to **Developer**.

**Expected outcome:**
- Developer profile loads from local config/API (`/api/developer`): name, GitHub, email.
- The stack panel shows local technologies: Flask, HTML/CSS/ES modules, Python services, JSON data, ReportLab PDFs.
- This profile is also used in generated PDF footers.

---

## 6. Validation, Safety, and Recovery Behaviors

### Prompt 28: Try an invalid trip input
**Prompt:** "Estimate a trip with 0 nights and invalid values and show me the validation error."

**Where to go / what to click:**
1. Go to **Trip planner**.
2. Enter invalid values (e.g., empty departure city, days < 1, nights > days, invalid budget).
3. Click **Estimate**.

**Expected outcome:**
- The app shows a clear validation/error status message.
- No invalid trip is saved.
- Existing data remains unchanged.

### Prompt 29: Cancel a destructive action
**Prompt:** "I clicked delete by mistake - let me cancel it."

**Where to go / what to click:**
1. Click **Delete** on a trip, expense, category, or budget.
2. In the browser confirm dialog, click **Cancel**.

**Expected outcome:**
- The action is aborted.
- No record is deleted/archived.

### Prompt 30: Use the app on mobile width
**Prompt:** "Open the app on my phone and navigate between modules."

**Where to go / what to click:**
1. Resize browser to mobile width or open on a phone.
2. Use the mobile navigation control/drawer (if visible) to open the rail.
3. Tap a module; tap outside/scrim or press Escape to close the drawer.

**Expected outcome:**
- Layout adapts to small screens with no horizontal overflow.
- Navigation drawer opens/closes correctly.
- All major modules remain usable.

---

## Quick Feature Coverage Checklist

- [ ] Dashboard: focus month, stats, recent activity, shortcuts
- [ ] Navigation: sidebar, topbar buttons, breadcrumb, remembered view
- [ ] Trip: estimate, itinerary, alternatives, save, edit preview/confirm/cancel, PDF, delete
- [ ] Budget: create, select, category add/edit/archive/delete-reassign, expense add/edit/delete, summary, confirm, PDF, delete
- [ ] Reports: list, refresh, download, missing-file state
- [ ] Developer: profile and local stack info
- [ ] Safety: confirmations, validation errors, no-save-until-confirm behavior
- [ ] Responsive/mobile: drawer navigation and layout