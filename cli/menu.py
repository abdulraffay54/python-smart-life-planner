"""Menu-driven terminal interface using the shared Python services."""

import webbrowser

from cli.input_helpers import (
    confirm,
    print_money,
    print_rule,
    prompt_choice,
    prompt_integer,
    prompt_money,
    prompt_text,
    prompt_validated,
)
from utils.errors import SmartLifePlannerError
from utils.money import format_pkr
from utils.validators import validate_date, validate_month


class CommandLineInterface:
    def __init__(self, planner):
        self.planner = planner

    def run(self) -> None:
        while True:
            print_rule("SMART LIFE PLANNER")
            print("1. Pakistan Trip Planner")
            print("2. Monthly Budget Manager")
            print("3. View Previous Reports")
            print("4. Developer Information")
            print("5. Exit")
            choice = prompt_text("Select option", allow_blank=True)
            try:
                if choice == "1":
                    self._trip_menu()
                elif choice == "2":
                    self._budget_menu()
                elif choice == "3":
                    self._reports_menu()
                elif choice == "4":
                    self._developer_information()
                elif choice == "5":
                    print("Goodbye!")
                    return
                else:
                    print("Invalid menu option. Choose 1-5.")
            except SmartLifePlannerError as error:
                print(f"Error: {error.message}")
            except SystemExit:
                raise

    def _trip_menu(self) -> None:
        while True:
            print_rule("PAKISTAN TRIP PLANNER")
            print("1. Create and estimate a trip")
            print("2. Calculate alternatives for a draft")
            print("3. List saved trips")
            print("4. View trip details and itinerary")
            print("5. Modify a saved trip")
            print("6. Generate trip PDF report")
            print("7. Delete saved trip")
            print("8. Back to main menu")
            choice = prompt_text("Select option", allow_blank=True)
            try:
                if choice == "1":
                    estimate = self.planner.estimate_trip(self._trip_payload())
                    self._print_estimate(estimate)
                    if confirm("Save this confirmed trip?"):
                        saved = self.planner.save_trip(estimate["inputs"])
                        print(f"Trip saved: {saved['id']}")
                elif choice == "2":
                    result = self.planner.optimize_trip(self._trip_payload())
                    self._print_alternatives(result)
                elif choice == "3":
                    self._list_trips()
                elif choice == "4":
                    trip = self._select_trip()
                    if trip:
                        self._print_estimate(trip, show_itinerary=True)
                elif choice == "5":
                    self._modify_trip()
                elif choice == "6":
                    trip = self._select_trip()
                    if trip:
                        report = self.planner.generate_trip_report(trip["id"])
                        print(f"Report generated: {report['relative_path']}")
                elif choice == "7":
                    trip = self._select_trip()
                    if trip and confirm("Delete this trip permanently?", default=False):
                        self.planner.delete_trip(trip["id"])
                        print("Trip deleted.")
                elif choice == "8":
                    return
                else:
                    print("Invalid option. Choose 1-8.")
            except SmartLifePlannerError as error:
                print(f"Error: {error.message}")

    def _budget_menu(self) -> None:
        current_id = None
        while True:
            print_rule("MONTHLY BUDGET MANAGER")
            if current_id:
                print(f"Active budget ID: {current_id}")
            print("1. Create monthly budget")
            print("2. Select monthly budget")
            print("3. Add category")
            print("4. Update category")
            print("5. Delete/archive category")
            print("6. Add expense")
            print("7. Update expense")
            print("8. Delete expense")
            print("9. View summary and records")
            print("10. Confirm budget for reporting")
            print("11. Generate monthly PDF report")
            print("12. List budgets")
            print("13. Delete budget")
            print("14. Back to main menu")
            choice = prompt_text("Select option", allow_blank=True)
            try:
                if choice == "1":
                    created = self._create_budget()
                    current_id = created["id"]
                elif choice == "2":
                    selected = self._select_budget()
                    current_id = selected["id"] if selected else current_id
                elif choice == "3":
                    budget_id = current_id or self._require_budget_id()
                    if budget_id:
                        category = self.planner.add_category(
                            budget_id,
                            {
                                "name": prompt_text("Category name"),
                                "planned_amount": str(
                                    prompt_money("Planned amount (PKR)", positive=False, allow_zero=True)
                                ),
                                "treat_as_savings": confirm("Treat as savings transfer?"),
                            },
                        )
                        print(f"Category added: {category['name']}")
                elif choice == "4":
                    budget_id = current_id or self._require_budget_id()
                    if budget_id:
                        self._update_category(budget_id)
                elif choice == "5":
                    budget_id = current_id or self._require_budget_id()
                    if budget_id:
                        self._delete_category(budget_id)
                elif choice == "6":
                    budget_id = current_id or self._require_budget_id()
                    if budget_id:
                        self._add_expense(budget_id)
                elif choice == "7":
                    budget_id = current_id or self._require_budget_id()
                    if budget_id:
                        self._update_expense(budget_id)
                elif choice == "8":
                    budget_id = current_id or self._require_budget_id()
                    if budget_id:
                        self._delete_expense(budget_id)
                elif choice == "9":
                    budget_id = current_id or self._require_budget_id()
                    if budget_id:
                        self._print_budget(self.planner.get_budget(budget_id))
                elif choice == "10":
                    budget_id = current_id or self._require_budget_id()
                    if budget_id:
                        self.planner.confirm_budget(budget_id)
                        print("Budget confirmed for reporting.")
                elif choice == "11":
                    budget_id = current_id or self._require_budget_id()
                    if budget_id:
                        budget = self.planner.get_budget(budget_id)
                        if budget["status"] != "confirmed":
                            if not confirm("Confirm budget now?"):
                                print("Budget not confirmed; PDF not generated.")
                                continue
                            self.planner.confirm_budget(budget_id)
                        report = self.planner.generate_budget_report(budget_id)
                        print(f"Report generated: {report['relative_path']}")
                elif choice == "12":
                    self._list_budgets()
                elif choice == "13":
                    budget_id = current_id or self._require_budget_id()
                    if budget_id and confirm("Delete this budget permanently?", default=False):
                        self.planner.delete_budget(budget_id)
                        if current_id == budget_id:
                            current_id = None
                        print("Budget deleted.")
                elif choice == "14":
                    return
                else:
                    print("Invalid option. Choose 1-14.")
            except SmartLifePlannerError as error:
                print(f"Error: {error.message}")

    def _reports_menu(self) -> None:
        while True:
            print_rule("PREVIOUS REPORTS")
            reports = self.planner.list_reports()
            if not reports:
                print("No reports generated yet.")
            else:
                for report in reports:
                    status = "available" if report["available"] else "file missing"
                    print(
                        f"{report['id']} | {report['type']} | {report['generated_at']} | "
                        f"{status} | {report['relative_path']}"
                    )
            print("1. Open a report by ID")
            print("2. Back to main menu")
            choice = prompt_text("Select option", allow_blank=True)
            if choice == "1":
                report_id = prompt_text("Report ID", allow_blank=True)
                if not report_id:
                    continue
                match = next((item for item in reports if item["id"] == report_id), None)
                if not match or not match["available"]:
                    print("Report not available.")
                    continue
                try:
                    path = self.planner.report_download_path(match["id"])
                except SmartLifePlannerError as error:
                    print(f"Error: {error.message}")
                    continue
                print(f"Report path: {path}")
                if confirm("Open in default viewer?"):
                    webbrowser.open(path.as_uri())
            elif choice == "2":
                return
            else:
                print("Invalid option. Choose 1-2.")

    def _developer_information(self) -> None:
        developer = self.planner.developer()
        print_rule("DEVELOPER INFORMATION")
        print(f"Name: {developer['developer_name']}")
        print(f"GitHub: @{developer['github_username']}")
        print(f"Email: {developer['email']}")

    def _trip_payload(self, current: dict | None = None) -> dict:
        catalogue = self.planner.destinations()
        destinations = catalogue["destinations"]
        limits = self.planner.settings["trip_limits"]
        current_inputs = current["inputs"] if current else {}

        print("Destinations:")
        for destination in destinations:
            print(f"  {destination['id']} - {destination['name']} ({destination['category']})")
        types = list(catalogue["destination_types"])
        destination_type = prompt_choice(
            "Destination type", [value for value in types if value in types] or types
        )
        matching = [
            item
            for item in destinations
            if destination_type == "Any" or item["category"] == destination_type
        ]
        default_destination = matching[0]["id"] if matching else destinations[0]["id"]
        destination_id = prompt_text(
            "Destination ID (blank to let planner choose by type)", allow_blank=True
        )
        while not destination_id and destination_type == "Any":
            print("Choose a destination ID or a specific destination type.")
            destination_id = prompt_text("Destination ID", allow_blank=True)
        destination_id = destination_id or default_destination
        reference = next(
            (item for item in destinations if item["id"] == destination_id),
            matching[0] if matching else destinations[0],
        )
        travel_category = prompt_choice(
            "Travel category", sorted(reference["travel_options"].keys())
        )
        transport = prompt_choice(
            "Transportation preference",
            sorted(reference["travel_options"][travel_category]["transport"].keys()),
        )
        accommodation = prompt_choice(
            "Accommodation preference",
            sorted(reference["travel_options"][travel_category]["accommodation"].keys()),
        )
        days = prompt_integer(
            "Number of days",
            min_value=int(limits["min_days"]),
            max_value=int(limits["max_days"]),
        )
        nights = prompt_integer("Number of nights", min_value=0, max_value=days)
        return {
            "budget": str(
                prompt_money("Available budget (PKR)", positive=True)
                if not current_inputs
                else prompt_money(
                    f"Available budget (PKR) [current {current_inputs['budget']}]", positive=True
                )
            ),
            "travellers": prompt_integer(
                "Number of travellers",
                min_value=int(limits["min_travellers"]),
                max_value=int(limits["max_travellers"]),
            ),
            "destination_id": destination_id,
            "departure_city": prompt_text("Departure city"),
            "days": days,
            "nights": nights,
            "travel_category": travel_category,
            "transportation_preference": transport,
            "accommodation_preference": accommodation,
            "destination_type": destination_type,
        }

    def _print_estimate(self, estimate: dict, *, show_itinerary: bool = False) -> None:
        costs = estimate["costs"]
        feasibility = estimate["feasibility"]
        print_rule("TRIP ESTIMATE")
        print(f"Destination: {estimate['destination']['name']}")
        print(f"Feasibility: {feasibility['status']}")
        print_money("Transportation", costs["transportation"])
        print(f"Required rooms: {costs['required_rooms']}")
        print_money("Accommodation", costs["accommodation"])
        print_money("Food", costs["food"])
        print_money("Activities", costs["activities"])
        print_money("Miscellaneous", costs["miscellaneous"])
        print_money("Emergency allowance", costs["emergency_allowance"])
        print_money("Total estimated cost", costs["total"])
        print(f"Cost per person: {format_pkr(feasibility['cost_per_person'])}")
        print(f"Remaining budget: {format_pkr(feasibility['remaining_budget'])}")
        print(f"Shortage: {format_pkr(feasibility['shortage'])}")
        if show_itinerary:
            print_rule("DAY-WISE ITINERARY")
            for day in estimate["itinerary"]:
                print(f"Day {day['day']}: {day['title']}")
                for item in day["items"]:
                    if isinstance(item, dict):
                        time = item.get("time", "")
                        text = item.get("text", item.get("activity", ""))
                        print(f"  - {f'{time} ' if time else ''}{text}".strip())
                    else:
                        print(f"  - {item}")

    def _print_alternatives(self, result: dict) -> None:
        print_rule("TRIP ALTERNATIVES")
        for message in result["messages"]:
            print(message)
        if "budget_increase" in result:
            increase = result["budget_increase"]
            print_money("Minimum budget required", increase["minimum_budget_required"])
            print_money("Additional budget needed", increase["additional_budget_needed"])
        for index, alternative in enumerate(result["alternatives"][:10], start=1):
            changes = ", ".join(
                f"{key}: {value['from']} -> {value['to']}"
                for key, value in alternative["changes"].items()
            )
            print(
                f"{index}. {alternative['destination']['name']} | "
                f"{format_pkr(alternative['costs']['total'])} | "
                f"remaining {format_pkr(alternative['feasibility']['remaining_budget'])}"
            )
            print(f"   Changes: {changes or 'none'}")

    def _list_trips(self) -> None:
        trips = self.planner.list_trips()
        print_rule("SAVED TRIPS")
        if not trips:
            print("No saved trips yet.")
            return
        for trip in trips:
            print(
                f"{trip['id']} | {trip['inputs']['destination_id']} | "
                f"{trip['inputs']['days']}d/{trip['inputs']['nights']}n | "
                f"{format_pkr(trip['costs']['total'])} | {trip['feasibility']['status']}"
            )

    def _select_trip(self) -> dict | None:
        trips = self.planner.list_trips()
        if not trips:
            print("No saved trips yet.")
            return None
        self._list_trips()
        trip_id = prompt_text("Trip ID", allow_blank=True)
        if not trip_id:
            return None
        return self.planner.get_trip(trip_id)

    def _modify_trip(self) -> None:
        trip = self._select_trip()
        if not trip:
            return
        draft = self._trip_payload(trip)
        preview = self.planner.preview_trip_edit(trip["id"], draft)
        before = preview["before"]
        after = preview["after"]
        print_rule("PROPOSED CHANGES")
        for key, value in preview["changes"].items():
            print(f"{key}: {value['from']} -> {value['to']}")
        print_money("Total before", before["costs"]["total"])
        print_money("Total after", after["costs"]["total"])
        print(f"Feasibility before: {before['feasibility']['status']}")
        print(f"Feasibility after: {after['feasibility']['status']}")
        if confirm("Confirm these changes?"):
            self.planner.confirm_trip_edit(trip["id"], draft, True)
            print("Trip changes saved.")
        else:
            print("Changes cancelled; saved trip was not modified.")

    def _create_budget(self) -> dict:
        month = prompt_validated("Budget month (YYYY-MM)", validate_month)
        budget_types = tuple(self.planner.settings["budget_types"].keys())
        budget_type = prompt_choice("Budget type", budget_types)
        amount = prompt_money("Total available amount (PKR)")
        created = self.planner.create_budget(
            {"month": month, "type": budget_type, "available_amount": str(amount)}
        )
        print(f"Budget created for {created['month']}: {created['id']}")
        return created

    def _list_budgets(self) -> None:
        budgets = self.planner.list_budgets()
        print_rule("SAVED BUDGETS")
        if not budgets:
            print("No saved budgets yet.")
            return
        for budget in budgets:
            print(
                f"{budget['id']} | {budget['month']} | {budget['type']} | "
                f"{format_pkr(budget['available_amount'])} | {budget['status']}"
            )

    def _require_budget_id(self) -> str | None:
        budgets = self.planner.list_budgets()
        if not budgets:
            print("Create a monthly budget first.")
            return None
        self._list_budgets()
        return prompt_text("Budget ID", allow_blank=True)

    def _select_budget(self) -> dict | None:
        budget_id = self._require_budget_id()
        return self.planner.get_budget(budget_id) if budget_id else None

    def _update_category(self, budget_id: str) -> None:
        budget = self.planner.get_budget(budget_id)
        print("Categories:")
        for category in budget["categories"]:
            print(f"  {category['id']} - {category['name']}")
        category_id = prompt_text("Category ID", allow_blank=True)
        if not category_id:
            return
        current = next(
            (item for item in budget["categories"] if item["id"] == category_id), None
        )
        if not current:
            print("Category not found.")
            return
        self.planner.update_category(
            budget_id,
            category_id,
            {
                "name": prompt_text("New name (blank to keep)", allow_blank=True) or current["name"],
                "planned_amount": str(
                    prompt_money("Planned amount (PKR)", positive=False, allow_zero=True)
                ),
                "treat_as_savings": confirm(
                    "Treat as savings transfer?", default=current["treat_as_savings"]
                ),
            },
        )
        print("Category updated.")

    def _delete_category(self, budget_id: str) -> None:
        budget = self.planner.get_budget(budget_id)
        print("Categories:")
        for category in budget["categories"]:
            print(f"  {category['id']} - {category['name']} (active: {category['active']})")
        category_id = prompt_text("Category ID", allow_blank=True)
        if not category_id:
            return
        if not confirm("Delete or archive this category?", default=False):
            return
        if confirm("Archive instead of delete?"):
            self.planner.delete_category(budget_id, category_id, None, True)
            print("Category archived.")
            return
        reassign_to = prompt_text("Reassign expenses to category ID (blank if none)", allow_blank=True)
        self.planner.delete_category(budget_id, category_id, reassign_to or None, False)
        print("Category deleted.")

    def _category_choices(self, budget: dict) -> list[str]:
        return [f"{item['id']} - {item['name']}" for item in budget["categories"]]

    def _add_expense(self, budget_id: str) -> None:
        budget = self.planner.get_budget(budget_id)
        choice = prompt_choice("Expense category", self._category_choices(budget))
        category_id = choice.split(" - ", 1)[0]
        self.planner.add_expense(
            budget_id,
            {
                "category_id": category_id,
                "description": prompt_text("Description"),
                "amount": str(prompt_money("Amount (PKR)", positive=False, allow_zero=True)),
                "date": prompt_validated("Date (YYYY-MM-DD)", validate_date),
            },
        )
        print("Expense added.")

    def _update_expense(self, budget_id: str) -> None:
        budget = self.planner.get_budget(budget_id)
        if not budget["expenses"]:
            print("No expenses recorded yet.")
            return
        for expense in budget["expenses"]:
            print(
                f"  {expense['id']} | {expense['description']} | "
                f"{format_pkr(expense['amount'])} | {expense['date']}"
            )
        expense_id = prompt_text("Expense ID", allow_blank=True)
        if not expense_id:
            return
        current = next((item for item in budget["expenses"] if item["id"] == expense_id), None)
        if not current:
            print("Expense not found.")
            return
        self.planner.update_expense(
            budget_id,
            expense_id,
            {
                "description": prompt_text("Description (blank to keep)", allow_blank=True)
                or current["description"],
                "amount": str(
                    prompt_money("Amount (PKR)", positive=False, allow_zero=True)
                ),
                "date": prompt_validated("Date (YYYY-MM-DD)", validate_date),
            },
        )
        print("Expense updated.")

    def _delete_expense(self, budget_id: str) -> None:
        budget = self.planner.get_budget(budget_id)
        if not budget["expenses"]:
            print("No expenses recorded yet.")
            return
        for expense in budget["expenses"]:
            print(f"  {expense['id']} | {expense['description']} | {format_pkr(expense['amount'])}")
        expense_id = prompt_text("Expense ID", allow_blank=True)
        if expense_id and confirm("Delete this expense?", default=False):
            self.planner.delete_expense(budget_id, expense_id)
            print("Expense deleted.")

    def _print_budget(self, budget: dict) -> None:
        summary = budget["summary"]
        print_rule(f"BUDGET {budget['month']} ({budget['type']})")
        for label, key in [
            ("Available amount", "available_amount"),
            ("Total planned", "planned_total"),
            ("Total actual", "actual_total"),
            ("Unallocated", "unallocated"),
            ("Remaining balance", "remaining_cash"),
            ("Savings", "savings"),
        ]:
            print_money(label, summary[key])
        print(f"Savings percentage: {summary['savings_percentage']}%")
        print(f"Overall overspending: {summary['overall_overspent']}")
        print(f"Over-allocated plan: {summary['over_allocated']}")
        print("Categories:")
        for row in summary["category_breakdown"]:
            flag = " OVERSPENT" if row["overspent"] else ""
            print(
                f"  {row['name']}: planned {format_pkr(row['planned'])} | "
                f"actual {format_pkr(row['actual'])}{flag}"
            )
        print("Expenses:")
        if not budget["expenses"]:
            print("  None")
        for expense in budget["expenses"]:
            print(
                f"  {expense['id']} | {expense['description']} | "
                f"{format_pkr(expense['amount'])} | {expense['date']}"
            )
