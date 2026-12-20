"""Demo catalog: 100 MCP tools across 10 domains + 60 labelled requests.

Deliberately realistic, not rigged: several tools are near-siblings whose
descriptions overlap (refund vs void vs dispute, draft vs send vs reply,
create event vs reminder, merge contacts vs merge tickets). That overlap
is exactly why binding all 100 schemas confuses a model, and why routing
has to be measured rather than assumed.

Tool tuple: (domain, action, description, properties, required, tags)
Property spec: "name:type:description" joined by "|"; enum as
"name:string:description[low,normal,high]".
"""
from __future__ import annotations

from .schemas import ToolSpec

_T = [
    # ---- calendar -------------------------------------------------------
    ("calendar", "create_event", "Create a calendar event or meeting with a title, start time, duration and attendees, and send invitations.", "title:string:Event title|start:string:Start time, ISO or natural|duration_minutes:integer:Length in minutes|attendees:array:Attendee names or emails", "title,start", "meeting schedule invite appointment"),
    ("calendar", "update_event", "Change the time, title, location or attendees of an existing calendar event or meeting.", "event_id:string:Event identifier or title|changes:string:What to change", "event_id,changes", "reschedule move meeting edit"),
    ("calendar", "cancel_event", "Cancel an existing calendar event or appointment and notify attendees it is cancelled.", "event_id:string:Event identifier or title|reason:string:Cancellation reason", "event_id", "cancel appointment delete meeting"),
    ("calendar", "list_events", "List calendar events and meetings in a date range, optionally for one person.", "start:string:Range start|end:string:Range end|person:string:Whose calendar", "start,end", "agenda schedule whats on"),
    ("calendar", "find_free_slot", "Find a time when several people are all free for a meeting of a given length.", "attendees:array:People who must attend|duration_minutes:integer:Length in minutes|window:string:Search window", "attendees,duration_minutes", "availability free busy slot"),
    ("calendar", "create_reminder", "Create a personal reminder that alerts one person at a time; no attendees, no meeting.", "text:string:What to remember|remind_at:string:When to alert", "text,remind_at", "remind alert nudge todo"),
    ("calendar", "book_room", "Reserve a meeting room with a capacity and location for a time slot.", "capacity:integer:Seats needed|start:string:Start time|location:string:Building or floor", "capacity,start", "room reserve space"),
    ("calendar", "invite_attendees", "Add attendees to an existing calendar event and send them invitations.", "event_id:string:Event identifier or title|attendees:array:People to add", "event_id,attendees", "invite add people meeting"),
    ("calendar", "set_out_of_office", "Mark a person out of office for a date range and decline meetings in that window.", "start:string:First day away|end:string:Last day away|message:string:Auto-reply message", "start,end", "ooo vacation away holiday"),
    ("calendar", "get_event_details", "Get full details of one calendar event: time, place, attendees, description.", "event_id:string:Event identifier or title", "event_id", "details meeting info"),
    # ---- email ----------------------------------------------------------
    ("email", "send_email", "Send a new email message to recipients with a subject and body, immediately.", "to:array:Recipients|subject:string:Subject line|body:string:Message body", "to,subject,body", "mail message write"),
    ("email", "reply_email", "Reply to an existing email thread, keeping its subject and recipients.", "thread_id:string:Thread or subject|body:string:Reply body", "thread_id,body", "respond answer mail"),
    ("email", "forward_email", "Forward an existing email message to new recipients.", "message_id:string:Message identifier or subject|to:array:New recipients", "message_id,to", "forward share mail"),
    ("email", "search_emails", "Search the mailbox for emails matching a sender, subject or keyword in a period.", "query:string:Search terms|sender:string:From address|period:string:Date range", "query", "find mail inbox"),
    ("email", "archive_email", "Archive email messages matching a query so they leave the inbox but are kept.", "query:string:Which messages to archive", "query", "archive inbox cleanup"),
    ("email", "create_draft", "Create an email draft that is saved but NOT sent, for later editing.", "to:array:Recipients|subject:string:Subject line|body:string:Draft body", "subject,body", "draft compose unsent"),
    ("email", "schedule_email", "Schedule an email to be sent automatically at a future time.", "to:array:Recipients|subject:string:Subject line|body:string:Message body|send_at:string:Future send time", "to,subject,send_at", "schedule later delayed send"),
    ("email", "unsubscribe_sender", "Unsubscribe from a marketing sender so their emails stop arriving.", "sender:string:Sender name or address", "sender", "unsubscribe marketing stop mail"),
    ("email", "label_email", "Apply a label or folder tag to email messages matching a query.", "query:string:Which messages|label:string:Label to apply", "query,label", "label tag folder organize"),
    ("email", "get_thread", "Read the full contents of one email thread, all messages in order.", "thread_id:string:Thread or subject", "thread_id", "read thread conversation"),
    # ---- files ----------------------------------------------------------
    ("files", "upload_file", "Upload a local file to shared storage in a folder.", "path:string:Local file path|folder:string:Destination folder", "path", "upload store save"),
    ("files", "download_file", "Download a file from shared storage to the local machine.", "file_id:string:File name or identifier", "file_id", "download get fetch"),
    ("files", "share_file", "Share a file with people, granting view or edit permission.", "file_id:string:File name or identifier|people:array:Who to share with|permission:string:Access level[view,comment,edit]", "file_id,people", "share permission access"),
    ("files", "delete_file", "Permanently delete a file from shared storage.", "file_id:string:File name or identifier", "file_id", "delete remove trash"),
    ("files", "search_files", "Search shared storage for files by name, type or content keywords.", "query:string:Search terms", "query", "find document search"),
    ("files", "rename_file", "Rename a file in shared storage, keeping its location and contents.", "file_id:string:Current file name|new_name:string:New name", "file_id,new_name", "rename title"),
    ("files", "move_file", "Move a file from one folder to another in shared storage.", "file_id:string:File name or identifier|folder:string:Destination folder", "file_id,folder", "move folder organize"),
    ("files", "get_file_metadata", "Get a file's owner, size, type and last-modified time without downloading it.", "file_id:string:File name or identifier", "file_id", "metadata owner modified size"),
    ("files", "create_folder", "Create a new folder in shared storage, optionally inside another folder.", "name:string:Folder name|parent:string:Parent folder", "name", "folder directory new"),
    ("files", "restore_file_version", "Restore an earlier version of a file from its version history.", "file_id:string:File name or identifier|version:string:Which version or date", "file_id,version", "restore version history rollback"),
    # ---- payments -------------------------------------------------------
    ("payments", "charge_card", "Charge a customer's saved card a one-time amount and capture the payment.", "customer_id:string:Customer identifier|amount:number:Amount in USD|description:string:Charge description", "customer_id,amount", "charge bill card payment"),
    ("payments", "refund_payment", "Refund a settled payment back to the customer's original payment method.", "customer_id:string:Customer identifier|amount:number:Refund amount in USD|reason:string:Refund reason", "customer_id,amount", "refund money back return"),
    ("payments", "void_payment", "Void an authorization that has not settled yet, releasing the hold; no money moves.", "payment_id:string:Authorization identifier|amount:number:Amount in USD", "payment_id", "void authorization hold unsettled"),
    ("payments", "issue_invoice", "Create and send an invoice to a customer for an amount due by a date.", "customer:string:Customer name|amount:number:Amount in USD|due_days:integer:Days until due", "customer,amount", "invoice bill due"),
    ("payments", "send_payment_link", "Send a customer a hosted link to pay an amount by card.", "customer_id:string:Customer identifier|amount:number:Amount in USD", "customer_id,amount", "payment link checkout"),
    ("payments", "check_balance", "Check the current balance of a bank or payments account.", "account:string:Account name", "account", "balance funds account"),
    ("payments", "transfer_funds", "Transfer funds between accounts or to an external bank account.", "from_account:string:Source account|to_account:string:Destination account|amount:number:Amount in USD", "from_account,to_account,amount", "transfer wire send money"),
    ("payments", "create_subscription", "Start a recurring subscription plan billing a customer every period.", "customer_id:string:Customer identifier|amount:number:Amount per period in USD|interval:string:Billing interval[month,year]", "customer_id,amount", "subscription recurring plan"),
    ("payments", "cancel_subscription", "Cancel a customer's recurring subscription so future billing stops.", "customer_id:string:Customer identifier", "customer_id", "cancel subscription stop billing"),
    ("payments", "dispute_charge", "Open a dispute or chargeback for a charge believed to be fraudulent or wrong.", "charge_id:string:Charge identifier or description|amount:number:Disputed amount in USD|reason:string:Dispute reason", "charge_id,reason", "dispute chargeback fraud challenge"),
    # ---- crm ------------------------------------------------------------
    ("crm", "create_contact", "Create a new CRM contact for a person at a company.", "name:string:Person name|company:string:Company|email:string:Email address", "name", "contact person add"),
    ("crm", "update_contact", "Update fields on an existing CRM contact, such as email, phone or title.", "contact_id:string:Contact name or identifier|changes:string:What to change", "contact_id,changes", "update contact edit"),
    ("crm", "search_contacts", "Search CRM contacts by name, company or email.", "query:string:Search terms", "query", "find contact people"),
    ("crm", "log_call", "Log a sales call or meeting note against a customer account in the CRM.", "account:string:Customer account|summary:string:Call summary", "account,summary", "log call note activity"),
    ("crm", "create_deal", "Create a sales deal or opportunity with an account, value and close period.", "account:string:Customer account|value:number:Deal value in USD|period:string:Expected close period", "account,value", "deal opportunity pipeline"),
    ("crm", "update_deal_stage", "Move an existing sales deal to a new pipeline stage.", "deal_id:string:Deal or account name|stage:string:New stage[qualification,discovery,proposal,negotiation,closed_won,closed_lost]", "deal_id,stage", "stage pipeline move deal"),
    ("crm", "assign_lead", "Assign an inbound lead to a sales representative to follow up.", "lead:string:Lead name or company|assignee:string:Representative name", "lead,assignee", "lead assign rep"),
    ("crm", "merge_contacts", "Merge two duplicate CRM contacts into one, keeping the combined history.", "contact_a:string:First contact|contact_b:string:Second contact", "contact_a,contact_b", "merge duplicate contacts"),
    ("crm", "get_customer_history", "Get the full interaction history for a customer account over a period.", "account:string:Customer account|period:string:Date range", "account", "history account activity"),
    ("crm", "add_note", "Add a free-text note to a CRM contact or account record.", "record_id:string:Contact or account|note:string:Note text", "record_id,note", "note comment crm"),
    # ---- support --------------------------------------------------------
    ("support", "create_ticket", "Create a support ticket describing a customer's problem or request.", "customer:string:Customer name|summary:string:Problem summary|priority:string:Priority[low,normal,high,urgent]", "customer,summary", "ticket issue help"),
    ("support", "assign_ticket", "Assign a support ticket to a support agent or team.", "ticket_id:string:Ticket identifier|assignee:string:Agent or team", "ticket_id,assignee", "assign ticket owner"),
    ("support", "escalate_ticket", "Escalate a support ticket to a higher support tier because it is blocked or urgent.", "ticket_id:string:Ticket identifier|tier:string:Target tier|reason:string:Escalation reason", "ticket_id", "escalate tier blocked"),
    ("support", "close_ticket", "Close a support ticket as resolved, with a resolution note.", "ticket_id:string:Ticket identifier|resolution:string:How it was resolved", "ticket_id", "close resolved done"),
    ("support", "add_ticket_comment", "Add a comment or update to an existing support ticket.", "ticket_id:string:Ticket identifier|comment:string:Comment text", "ticket_id,comment", "comment update ticket"),
    ("support", "search_knowledge_base", "Search help-center articles and knowledge base for how-to answers.", "query:string:Search terms", "query", "knowledge base help articles howto"),
    ("support", "check_sla", "Check SLA status and time remaining before breach for a support ticket.", "ticket_id:string:Ticket identifier", "ticket_id", "sla breach deadline"),
    ("support", "merge_tickets", "Merge two support tickets about the same issue into one ticket.", "ticket_a:string:First ticket|ticket_b:string:Second ticket", "ticket_a,ticket_b", "merge duplicate tickets"),
    ("support", "set_ticket_priority", "Change the priority level of a support ticket.", "ticket_id:string:Ticket identifier|priority:string:Priority[low,normal,high,urgent]", "ticket_id,priority", "priority urgent ticket"),
    ("support", "get_ticket_status", "Get the current status, owner and latest update of a support ticket.", "ticket_id:string:Ticket identifier", "ticket_id", "status ticket progress"),
    # ---- travel ---------------------------------------------------------
    ("travel", "search_flights", "Search available flights between cities on a date, with times and prices.", "origin:string:Departure city or airport|destination:string:Arrival city or airport|date:string:Travel date", "origin,destination,date", "flights search airfare"),
    ("travel", "book_flight", "Book a specific flight for a traveller and issue the ticket.", "flight_id:string:Flight identifier|traveller:string:Traveller name", "flight_id,traveller", "book flight ticket"),
    ("travel", "cancel_booking", "Cancel a travel booking such as a flight or hotel reservation.", "booking_id:string:Booking reference", "booking_id", "cancel booking reservation"),
    ("travel", "search_hotels", "Search hotels in a city for dates, with prices and ratings.", "city:string:City|check_in:string:Check-in date|nights:integer:Number of nights", "city,check_in", "hotels search stay"),
    ("travel", "book_hotel", "Book a hotel room for a traveller for given dates and nights.", "hotel:string:Hotel name|city:string:City|check_in:string:Check-in date|nights:integer:Number of nights", "hotel,check_in,nights", "book hotel room"),
    ("travel", "rent_car", "Reserve a rental car at an airport or city for a date range.", "location:string:Pickup location|start:string:Pickup date|end:string:Return date|car_class:string:Car class[compact,midsize,suv]", "location,start,end", "rental car rent"),
    ("travel", "check_flight_status", "Check live status, departure time and delays for a flight number today.", "flight_number:string:Flight number", "flight_number", "flight status delayed on time"),
    ("travel", "change_itinerary", "Change part of an existing trip itinerary, such as moving a return flight.", "booking_id:string:Booking reference or trip|change:string:What to change", "change", "change itinerary reschedule trip"),
    ("travel", "request_travel_approval", "Request manager approval for a business trip with an estimated cost.", "trip:string:Trip description|estimated_cost:number:Estimated cost in USD", "trip,estimated_cost", "approval trip manager"),
    ("travel", "get_trip_expenses", "List expenses recorded against a trip, with totals by category.", "trip_id:string:Trip identifier or name", "trip_id", "expenses trip costs"),
    # ---- code -----------------------------------------------------------
    ("code", "create_pull_request", "Open a pull request from a branch into a target branch for review.", "branch:string:Source branch|target:string:Target branch|title:string:PR title", "branch,target", "pull request pr merge"),
    ("code", "review_pull_request", "Submit a review with comments or approval on a pull request.", "pr_id:string:Pull request identifier|verdict:string:Verdict[approve,request_changes,comment]", "pr_id,verdict", "review pr approve"),
    ("code", "merge_pull_request", "Merge an approved pull request into its target branch.", "pr_id:string:Pull request identifier", "pr_id", "merge pr land"),
    ("code", "create_issue", "File a bug report or feature issue in the issue tracker.", "title:string:Issue title|description:string:Issue description", "title", "issue bug report"),
    ("code", "run_tests", "Run a test suite for a service or repository and report pass or fail.", "service:string:Service or repository|suite:string:Test suite", "service", "tests run ci"),
    ("code", "deploy_service", "Deploy a service version to an environment such as staging or production.", "service:string:Service name|environment:string:Environment[staging,production]", "service,environment", "deploy release ship"),
    ("code", "rollback_deployment", "Roll back a service deployment to the previous working version.", "service:string:Service name|environment:string:Environment[staging,production]", "service", "rollback revert deployment"),
    ("code", "search_code", "Search the codebase for a symbol, function or text pattern and where it is defined.", "query:string:Code search terms", "query", "search code find definition"),
    ("code", "get_build_status", "Get the status of the latest CI build for a branch or repository.", "branch:string:Branch name", "branch", "build ci status pipeline"),
    ("code", "create_branch", "Create a new git branch from a base branch.", "name:string:New branch name|base:string:Base branch", "name", "branch git create"),
    # ---- data -----------------------------------------------------------
    ("data", "run_sql_query", "Run a SQL query against the warehouse and return result rows.", "sql:string:SQL query or description|table:string:Main table", "sql", "sql query warehouse"),
    ("data", "create_dashboard", "Create a dashboard of charts for a metric or team.", "title:string:Dashboard title|metric:string:Main metric", "title", "dashboard charts"),
    ("data", "export_report", "Export a report or dataset to a file format such as CSV or PDF.", "report:string:Report name|format:string:File format[csv,pdf,xlsx]", "report,format", "export csv download report"),
    ("data", "schedule_report", "Schedule a report to be generated and sent on a recurring cadence.", "report:string:Report name|cadence:string:Cadence[daily,weekly,monthly]|recipients:array:Recipients", "report,cadence", "schedule report recurring"),
    ("data", "import_csv", "Import a CSV file into a warehouse table, creating or appending rows.", "file:string:CSV file name|table:string:Destination table", "file,table", "import csv load"),
    ("data", "check_data_quality", "Check a table for nulls, duplicates and stale rows and report issues.", "table:string:Table name", "table", "data quality nulls duplicates"),
    ("data", "create_alert", "Create an alert that fires when a metric crosses a threshold.", "metric:string:Metric name|condition:string:Threshold condition", "metric,condition", "alert threshold monitor"),
    ("data", "get_metric", "Get the current value of a business metric for a period.", "metric:string:Metric name|period:string:Period", "metric", "metric value kpi"),
    ("data", "forecast_metric", "Forecast a metric's future values from its historical trend.", "metric:string:Metric name|horizon:string:Forecast horizon", "metric,horizon", "forecast predict trend"),
    ("data", "share_dashboard", "Share a dashboard with people, granting view access.", "dashboard:string:Dashboard name|people:array:Who to share with", "dashboard,people", "share dashboard access"),
    # ---- hr -------------------------------------------------------------
    ("hr", "request_time_off", "Request paid time off or vacation days for a date range.", "start:string:First day off|end:string:Last day off|type:string:Leave type[pto,sick,parental]", "start,end", "pto vacation time off leave"),
    ("hr", "approve_time_off", "Approve or deny an employee's time-off request.", "employee:string:Employee name|decision:string:Decision[approve,deny]", "employee,decision", "approve pto leave"),
    ("hr", "check_leave_balance", "Check how many vacation or leave days an employee has remaining.", "employee:string:Employee name", "employee", "leave balance days remaining"),
    ("hr", "onboard_employee", "Start onboarding for a new hire: accounts, equipment and first-week plan.", "name:string:New hire name|start_date:string:First day", "name,start_date", "onboarding new hire"),
    ("hr", "offboard_employee", "Offboard a departing employee: revoke access and collect equipment.", "name:string:Employee name|last_day:string:Last working day", "name", "offboarding departing revoke"),
    ("hr", "update_payroll", "Update payroll details such as bank account, tax withholding or salary.", "employee:string:Employee name|changes:string:What to change", "employee,changes", "payroll salary bank"),
    ("hr", "submit_expense", "Submit an expense receipt for reimbursement with amount and category.", "amount:number:Amount in USD|category:string:Expense category|description:string:What it was for", "amount,category", "expense receipt reimbursement"),
    ("hr", "approve_expense", "Approve or deny an employee's submitted expense claim.", "employee:string:Employee name|amount:number:Amount in USD|decision:string:Decision[approve,deny]", "employee,decision", "approve expense claim"),
    ("hr", "schedule_interview", "Schedule a job interview with a candidate and interviewers.", "candidate:string:Candidate name|when:string:Interview time|interviewers:array:Interviewers", "candidate,when", "interview candidate hiring"),
    ("hr", "get_org_chart", "Get the org chart or reporting line for a person or team.", "person:string:Person or team", "person", "org chart manager reports"),
]


def _parse_props(spec: str) -> dict:
    props = {}
    for part in spec.split("|"):
        name, typ, desc = part.split(":", 2)
        entry = {"type": typ}
        if "[" in desc and desc.endswith("]"):
            desc, enum = desc[:-1].split("[", 1)
            entry["enum"] = enum.split(",")
        entry["description"] = desc
        props[name] = entry
    return props


def demo_tools() -> list[ToolSpec]:
    tools = []
    for domain, action, desc, props, required, tags in _T:
        tools.append(ToolSpec(
            name=f"{domain}_{action}", description=desc,
            input_schema={"type": "object", "properties": _parse_props(props),
                          "required": required.split(",") if required else []},
            domain=domain, tags=tuple(tags.split())))
    return tools


# 60 labelled requests: (request, gold tool, expected argument substrings)
# Expected values are checked case-insensitively against the flattened
# argument values the model produced — a deliberately lenient, stated rule.
REQUESTS: list[tuple[str, str, list[str]]] = [
    ("Set up a 45 minute project kickoff with Priya tomorrow at 10am", "calendar_create_event", ["kickoff", "priya"]),
    ("When are Priya, Sam and I all free for an hour next Tuesday?", "calendar_find_free_slot", ["priya", "sam"]),
    ("Cancel my dentist appointment on Friday afternoon", "calendar_cancel_event", ["dentist"]),
    ("Reserve a room for 8 people near the lobby tomorrow at 2pm", "calendar_book_room", ["8"]),
    ("Mark me out of office from Dec 24 to Jan 2 for the holiday", "calendar_set_out_of_office", ["dec 24"]),
    ("Remind me to renew my passport in 30 days", "calendar_create_reminder", ["passport"]),
    ("Email Priya the Q3 summary and ask her to review it by Friday", "email_send_email", ["priya", "q3"]),
    ("Find emails from finance about invoice 4471 last month", "email_search_emails", ["4471"]),
    ("Archive all the newsletters sitting in my inbox from last week", "email_archive_email", ["newsletter"]),
    ("Send the launch announcement tomorrow at 9am, not now", "email_schedule_email", ["launch", "9"]),
    ("Draft a reply to the vendor but do not send it yet", "email_create_draft", ["vendor"]),
    ("Stop getting marketing mail from ShopDeals", "email_unsubscribe_sender", ["shopdeals"]),
    ("Share budget.xlsx with Priya, view only", "files_share_file", ["budget.xlsx", "priya"]),
    ("Bring back yesterday's version of the contract document", "files_restore_file_version", ["contract"]),
    ("Find the signed NDA PDF from Acme", "files_search_files", ["nda"]),
    ("Move the onboarding docs into the HR folder", "files_move_file", ["onboarding", "hr"]),
    ("Who owns roadmap.pptx and when was it last changed?", "files_get_file_metadata", ["roadmap.pptx"]),
    ("Permanently delete the old export file temp.csv", "files_delete_file", ["temp.csv"]),
    ("Refund $49 to customer C-102 for the duplicate charge", "payments_refund_payment", ["c-102", "49"]),
    ("Void today's $200 authorization before it settles", "payments_void_payment", ["200"]),
    ("Invoice Acme $1,200 for consulting, due in 30 days", "payments_issue_invoice", ["acme", "1200"]),
    ("How much money is in our operating account right now?", "payments_check_balance", ["operating"]),
    ("Start a $29 per month plan for customer C-55", "payments_create_subscription", ["c-55", "29"]),
    ("Challenge the $899 charge from UnknownVendor as fraud", "payments_dispute_charge", ["899"]),
    ("Open a $50,000 opportunity with Acme for Q1", "crm_create_deal", ["acme", "50000"]),
    ("Move the Acme deal to the negotiation stage", "crm_update_deal_stage", ["acme", "negotiation"]),
    ("Combine the two duplicate contacts for Jane Smith into one", "crm_merge_contacts", ["jane smith"]),
    ("Log that I called Acme about the renewal and they want a discount", "crm_log_call", ["acme", "renewal"]),
    ("Give the new inbound lead from Globex to Sam to follow up", "crm_assign_lead", ["globex", "sam"]),
    ("Show everything we have done with Acme over the last year", "crm_get_customer_history", ["acme"]),
    ("Escalate ticket T-881 to tier 2, the customer is blocked", "support_escalate_ticket", ["t-881"]),
    ("Are we about to breach the SLA on ticket T-902?", "support_check_sla", ["t-902"]),
    ("Find help articles about resetting SSO passwords", "support_search_knowledge_base", ["sso"]),
    ("Combine tickets T-101 and T-102, they are the same outage", "support_merge_tickets", ["t-101", "t-102"]),
    ("Mark ticket T-777 as urgent priority", "support_set_ticket_priority", ["t-777", "urgent"]),
    ("Close ticket T-555, the issue was resolved by the patch", "support_close_ticket", ["t-555"]),
    ("Find flights from Minneapolis to Chicago next Friday morning", "travel_search_flights", ["minneapolis", "chicago"]),
    ("Book the Hilton in Chicago for 2 nights starting Dec 10", "travel_book_hotel", ["hilton", "2"]),
    ("Is flight DL1234 on time today?", "travel_check_flight_status", ["dl1234"]),
    ("Rent a compact car at ORD airport from Dec 10 to Dec 12", "travel_rent_car", ["ord"]),
    ("Move my return flight to Sunday evening instead", "travel_change_itinerary", ["sunday"]),
    ("Get manager approval for the Chicago trip, estimated $800", "travel_request_travel_approval", ["chicago", "800"]),
    ("Open a pull request from feature/login into main", "code_create_pull_request", ["feature/login", "main"]),
    ("Run the unit test suite for the payments service", "code_run_tests", ["payments"]),
    ("Roll back the api deployment to the previous working version", "code_rollback_deployment", ["api"]),
    ("Find where the retry logic is defined in the codebase", "code_search_code", ["retry"]),
    ("Did the latest CI build for the main branch pass?", "code_get_build_status", ["main"]),
    ("File a bug: the login page crashes on Safari", "code_create_issue", ["login", "safari"]),
    ("Query total revenue by month from the orders table", "data_run_sql_query", ["revenue"]),
    ("Export the churn report as a CSV file", "data_export_report", ["churn", "csv"]),
    ("Alert me if daily signups drop below 100", "data_create_alert", ["signup", "100"]),
    ("Forecast next quarter's revenue from the historical trend", "data_forecast_metric", ["revenue"]),
    ("Load customers.csv into the warehouse customers table", "data_import_csv", ["customers.csv"]),
    ("Check the orders table for nulls and duplicate rows", "data_check_data_quality", ["orders"]),
    ("Request PTO from Dec 24 to Jan 2", "hr_request_time_off", ["dec 24"]),
    ("How many vacation days do I have left this year?", "hr_check_leave_balance", []),
    ("Submit a $42 taxi receipt for reimbursement", "hr_submit_expense", ["42", "taxi"]),
    ("Approve Sam's $300 hotel expense claim", "hr_approve_expense", ["sam", "300"]),
    ("Schedule a panel interview with candidate Lee on Thursday", "hr_schedule_interview", ["lee", "thursday"]),
    ("Start onboarding for new hire Ana who joins on Monday", "hr_onboard_employee", ["ana", "monday"]),
]
