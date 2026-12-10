// Everything the theme shows that is about Inkasakti rather than about design:
// brand files, side menu, home shortcuts and figures, module headers.
// Edit this file to change what people see; the other scripts only draw it.
// Labels are English and translated by translations/id.csv. Every item is hidden
// from users who may not read (or, for perm "create", create) its doctype.
(function () {
	const A = "/assets/inkasakti_theme";

	const BRAND = {
		name: "Inkasakti",
		mark: A + "/brand/mark.svg",
		// horizontal logo for the dark side menu; set to null to show the mark and the name instead
		sidebar_logo: A + "/brand/logo-horizontal-on-dark.png",
	};

	// Home figures, in order of emphasis. tone: "yellow" (one per screen), "night", "plain".
	// A filter value "today" is replaced by the current date.
	const FIGURES = [
		{ label: "Active sales orders", doctype: "Sales Order", filters: { docstatus: 1, status: ["not in", ["Completed", "Closed", "Cancelled"]] }, route: "/desk/sales-order?docstatus=1", icon: "cart", tone: "yellow" },
		{ label: "Work orders in progress", doctype: "Work Order", filters: { docstatus: 1, status: ["in", ["Not Started", "In Process"]] }, route: "/desk/work-order", icon: "layers", tone: "night" },
		{ label: "Present today", doctype: "Attendance", filters: { docstatus: 1, status: "Present", attendance_date: "today" }, route: "/desk/attendance", icon: "users", tone: "plain" },
		{ label: "Unpaid sales invoices", doctype: "Sales Invoice", filters: { docstatus: 1, outstanding_amount: [">", 0] }, route: "/desk/sales-invoice", icon: "invoice", tone: "plain" },
	];

	// Home shortcuts. perm "create" checks create permission; app hides the item unless that app is installed.
	const SHORTCUTS = [
		{ label: "New sales order", route: "/desk/sales-order/new", doctype: "Sales Order", perm: "create", icon: "cart" },
		{ label: "New sales invoice", route: "/desk/sales-invoice/new", doctype: "Sales Invoice", perm: "create", icon: "invoice" },
		{ label: "Stock entry", route: "/desk/stock-entry/new", doctype: "Stock Entry", perm: "create", icon: "box" },
		{ label: "New work order", route: "/desk/work-order/new", doctype: "Work Order", perm: "create", icon: "layers" },
		{ label: "Stock balance", route: "/desk/query-report/Stock%20Balance", doctype: "Stock Ledger Entry", perm: "read", icon: "chart" },
		{ label: "New employee", route: "/desk/employee/new", doctype: "Employee", perm: "create", icon: "userplus" },
		{ label: "Apply for leave", route: "/desk/leave-application/new", doctype: "Leave Application", perm: "create", icon: "calendar" },
		{ label: "Open POS", route: "/pos", doctype: "Sales Invoice", perm: "create", icon: "shop", app: "posnext" },
	];

	// Side menu (wide screens): groups of links; a group with no readable link is hidden.
	const link = (label, route, doctype) => ({ label, route, doctype });
	const MENU = [
		{ title: "Sales", icon: "cart", links: [link("Sales orders", "/desk/sales-order", "Sales Order"), link("Quotations", "/desk/quotation", "Quotation"), link("Sales invoices", "/desk/sales-invoice", "Sales Invoice"), link("Delivery notes", "/desk/delivery-note", "Delivery Note"), link("Customers", "/desk/customer", "Customer")] },
		{ title: "Buying", icon: "bag", links: [link("Purchase orders", "/desk/purchase-order", "Purchase Order"), link("Material requests", "/desk/material-request", "Material Request"), link("Purchase invoices", "/desk/purchase-invoice", "Purchase Invoice"), link("Suppliers", "/desk/supplier", "Supplier")] },
		{ title: "Stock", icon: "box", links: [link("Items", "/desk/item", "Item"), link("Stock entries", "/desk/stock-entry", "Stock Entry"), link("Batches", "/desk/batch", "Batch"), link("Warehouses", "/desk/warehouse", "Warehouse"), link("Stock balance", "/desk/query-report/Stock%20Balance", "Stock Ledger Entry")] },
		{ title: "Manufacturing", icon: "layers", links: [link("Bills of materials", "/desk/bom", "BOM"), link("Work orders", "/desk/work-order", "Work Order"), link("Job cards", "/desk/job-card", "Job Card"), link("Production plans", "/desk/production-plan", "Production Plan")] },
		{ title: "Employees and attendance", icon: "users", links: [link("Employees", "/desk/employee", "Employee"), link("Attendance", "/desk/attendance", "Attendance"), link("Check-ins", "/desk/employee-checkin", "Employee Checkin"), link("Shift assignments", "/desk/shift-assignment", "Shift Assignment"), link("Leave applications", "/desk/leave-application", "Leave Application")] },
		{ title: "Payroll", icon: "wallet", links: [link("Payroll runs", "/desk/payroll-entry", "Payroll Entry"), link("Salary slips", "/desk/salary-slip", "Salary Slip"), link("Salary register", "/desk/query-report/Salary%20Register", "Salary Slip")] },
		{ title: "Accounting", icon: "database", links: [link("Payments", "/desk/payment-entry", "Payment Entry"), link("Journal entries", "/desk/journal-entry", "Journal Entry"), link("Chart of accounts", "/desk/account/view/tree", "Account")] },
		{ title: "Reports", icon: "chart", links: [link("General ledger", "/desk/query-report/General%20Ledger", "GL Entry"), link("Accounts receivable", "/desk/query-report/Accounts%20Receivable", "Sales Invoice"), link("Monthly attendance", "/desk/query-report/Monthly%20Attendance%20Sheet", "Attendance")] },
		{ title: "Settings", icon: "gear", links: [link("Company", "/desk/company", "Company"), link("Users", "/desk/user", "User"), link("System settings", "/desk/system-settings", "System Settings")] },
	];

	// Header shown above each module page. Keys of ALIAS are workspace names as Frappe shows them.
	// figures: { label, doctype, filters, route? }  actions: { label, doctype, create?, route? }
	const MODULES = {
		"HR": {
			"title": "People",
			"icon": "users",
			"subtitle": "Your team, documents and payroll in one place",
			"figures": [
				{
					"label": "Active employees",
					"doctype": "Employee",
					"filters": {
						"status": "Active"
					}
				},
				{
					"label": "Leave requests open",
					"doctype": "Leave Application",
					"filters": {
						"status": "Open"
					}
				},
				{
					"label": "Open job positions",
					"doctype": "Job Opening",
					"filters": {
						"status": "Open"
					}
				}
			],
			"actions": [
				{
					"label": "New employee",
					"doctype": "Employee",
					"create": true
				},
				{
					"label": "Apply leave",
					"doctype": "Leave Application",
					"create": true
				}
			]
		},
		"Leaves": {
			"title": "Leave",
			"icon": "calendar",
			"subtitle": "Applications, balances and policies",
			"figures": [
				{
					"label": "Awaiting approval",
					"doctype": "Leave Application",
					"filters": {
						"status": "Open"
					}
				},
				{
					"label": "Approved",
					"doctype": "Leave Application",
					"filters": {
						"status": "Approved",
						"docstatus": 1
					}
				},
				{
					"label": "Allocations",
					"doctype": "Leave Allocation",
					"filters": {
						"docstatus": 1
					}
				},
				{
					"label": "Leave types",
					"doctype": "Leave Type",
					"filters": {}
				}
			],
			"actions": [
				{
					"label": "Apply leave",
					"doctype": "Leave Application",
					"create": true
				},
				{
					"label": "Allocate leave",
					"doctype": "Leave Allocation",
					"create": true
				},
				{
					"label": "Leave balance",
					"doctype": "Leave Application",
					"route": "query-report/Employee Leave Balance"
				}
			]
		},
		"Payroll": {
			"title": "Payroll",
			"icon": "wallet",
			"subtitle": "Salary runs, slips and bank file",
			"figures": [
				{
					"label": "Draft payslips",
					"doctype": "Salary Slip",
					"filters": {
						"docstatus": 0
					}
				},
				{
					"label": "Approved payslips",
					"doctype": "Salary Slip",
					"filters": {
						"docstatus": 1
					}
				},
				{
					"label": "Payroll runs",
					"doctype": "Payroll Entry",
					"filters": {}
				},
				{
					"label": "Salary assignments",
					"doctype": "Salary Structure Assignment",
					"filters": {
						"docstatus": 1
					}
				},
				{
					"label": "Unpaid kasbon",
					"doctype": "Kasbon",
					"filters": {
						"docstatus": 1,
						"repayment_status": "Belum lunas"
					}
				}
			],
			"actions": [
				{
					"label": "New payroll run",
					"doctype": "Payroll Entry",
					"create": true
				},
				{
					"label": "New kasbon",
					"doctype": "Kasbon",
					"create": true
				},
				{
					"label": "Salary slips",
					"doctype": "Salary Slip"
				},
				{
					"label": "Salary register",
					"doctype": "Salary Slip",
					"route": "query-report/Salary Register"
				}
			]
		},
		"Attendance": {
			"title": "Shifts & attendance",
			"icon": "clock",
			"subtitle": "Shifts, check-ins and daily attendance",
			"figures": [
				{
					"label": "Present records",
					"doctype": "Attendance",
					"filters": {
						"status": "Present",
						"docstatus": 1
					}
				},
				{
					"label": "Absent records",
					"doctype": "Attendance",
					"filters": {
						"status": "Absent",
						"docstatus": 1
					}
				},
				{
					"label": "Check-ins",
					"doctype": "Employee Checkin",
					"filters": {}
				},
				{
					"label": "Shift assignments",
					"doctype": "Shift Assignment",
					"filters": {
						"docstatus": 1
					}
				}
			],
			"actions": [
				{
					"label": "Mark attendance",
					"doctype": "Attendance",
					"create": true
				},
				{
					"label": "Assign shift",
					"doctype": "Shift Assignment",
					"create": true
				},
				{
					"label": "Monthly sheet",
					"doctype": "Attendance",
					"route": "query-report/Monthly Attendance Sheet"
				}
			]
		},
		"Expenses": {
			"title": "Expenses",
			"icon": "receipt",
			"subtitle": "Claims, advances and travel",
			"figures": [
				{
					"label": "Draft claims",
					"doctype": "Expense Claim",
					"filters": {
						"docstatus": 0
					}
				},
				{
					"label": "Approved claims",
					"doctype": "Expense Claim",
					"filters": {
						"docstatus": 1
					}
				},
				{
					"label": "Advances",
					"doctype": "Employee Advance",
					"filters": {}
				},
				{
					"label": "Travel requests",
					"doctype": "Travel Request",
					"filters": {}
				}
			],
			"actions": [
				{
					"label": "New expense claim",
					"doctype": "Expense Claim",
					"create": true
				},
				{
					"label": "Request advance",
					"doctype": "Employee Advance",
					"create": true
				},
				{
					"label": "Unpaid claims",
					"doctype": "Expense Claim",
					"route": "query-report/Unpaid Expense Claim"
				}
			]
		},
		"Recruitment": {
			"title": "Recruitment",
			"icon": "userplus",
			"subtitle": "Openings, applicants and offers",
			"figures": [
				{
					"label": "Open positions",
					"doctype": "Job Opening",
					"filters": {
						"status": "Open"
					}
				},
				{
					"label": "Applicants",
					"doctype": "Job Applicant",
					"filters": {}
				},
				{
					"label": "Interviews",
					"doctype": "Interview",
					"filters": {}
				},
				{
					"label": "Offers",
					"doctype": "Job Offer",
					"filters": {}
				}
			],
			"actions": [
				{
					"label": "New opening",
					"doctype": "Job Opening",
					"create": true
				},
				{
					"label": "Add applicant",
					"doctype": "Job Applicant",
					"create": true
				},
				{
					"label": "New offer",
					"doctype": "Job Offer",
					"create": true
				}
			]
		},
		"Performance": {
			"title": "Performance",
			"icon": "target",
			"subtitle": "Appraisals, goals and training",
			"figures": [
				{
					"label": "Appraisals",
					"doctype": "Appraisal",
					"filters": {}
				},
				{
					"label": "Appraisal cycles",
					"doctype": "Appraisal Cycle",
					"filters": {}
				},
				{
					"label": "Goals",
					"doctype": "Goal",
					"filters": {}
				},
				{
					"label": "Training events",
					"doctype": "Training Event",
					"filters": {}
				}
			],
			"actions": [
				{
					"label": "New appraisal",
					"doctype": "Appraisal",
					"create": true
				},
				{
					"label": "New goal",
					"doctype": "Goal",
					"create": true
				}
			]
		},
		"Tenure": {
			"title": "Employee lifecycle",
			"icon": "refresh",
			"subtitle": "Joining, moving and leaving",
			"figures": [
				{
					"label": "Onboardings",
					"doctype": "Employee Onboarding",
					"filters": {}
				},
				{
					"label": "Promotions",
					"doctype": "Employee Promotion",
					"filters": {}
				},
				{
					"label": "Transfers",
					"doctype": "Employee Transfer",
					"filters": {}
				},
				{
					"label": "Separations",
					"doctype": "Employee Separation",
					"filters": {}
				}
			],
			"actions": [
				{
					"label": "Start onboarding",
					"doctype": "Employee Onboarding",
					"create": true
				},
				{
					"label": "New separation",
					"doctype": "Employee Separation",
					"create": true
				}
			]
		},
		"Selling": {
			"title": "Selling",
			"icon": "cart",
			"subtitle": "Quotations, orders and invoices",
			"figures": [
				{
					"label": "Quotations",
					"doctype": "Quotation",
					"filters": {
						"docstatus": 1
					}
				},
				{
					"label": "Open sales orders",
					"doctype": "Sales Order",
					"filters": {
						"docstatus": 1,
						"status": [
							"not in",
							[
								"Completed",
								"Closed"
							]
						]
					}
				},
				{
					"label": "Unpaid invoices",
					"doctype": "Sales Invoice",
					"filters": {
						"docstatus": 1,
						"outstanding_amount": [
							">",
							0
						]
					}
				},
				{
					"label": "Customers",
					"doctype": "Customer",
					"filters": {}
				}
			],
			"actions": [
				{
					"label": "New quotation",
					"doctype": "Quotation",
					"create": true
				},
				{
					"label": "New sales order",
					"doctype": "Sales Order",
					"create": true
				},
				{
					"label": "New invoice",
					"doctype": "Sales Invoice",
					"create": true
				},
				{
					"label": "New customer",
					"doctype": "Customer",
					"create": true
				}
			]
		},
		"Buying": {
			"title": "Buying",
			"icon": "bag",
			"subtitle": "Suppliers, orders and bills",
			"figures": [
				{
					"label": "Suppliers",
					"doctype": "Supplier",
					"filters": {}
				},
				{
					"label": "Purchase orders",
					"doctype": "Purchase Order",
					"filters": {
						"docstatus": 1
					}
				},
				{
					"label": "Unpaid bills",
					"doctype": "Purchase Invoice",
					"filters": {
						"docstatus": 1,
						"outstanding_amount": [
							">",
							0
						]
					}
				},
				{
					"label": "Material requests",
					"doctype": "Material Request",
					"filters": {}
				}
			],
			"actions": [
				{
					"label": "New purchase order",
					"doctype": "Purchase Order",
					"create": true
				},
				{
					"label": "New bill",
					"doctype": "Purchase Invoice",
					"create": true
				},
				{
					"label": "New supplier",
					"doctype": "Supplier",
					"create": true
				}
			]
		},
		"Stock": {
			"title": "Stock",
			"icon": "box",
			"subtitle": "Items, warehouses and movements",
			"figures": [
				{
					"label": "Items",
					"doctype": "Item",
					"filters": {
						"disabled": 0
					}
				},
				{
					"label": "Warehouses",
					"doctype": "Warehouse",
					"filters": {
						"is_group": 0
					}
				},
				{
					"label": "Stock entries",
					"doctype": "Stock Entry",
					"filters": {
						"docstatus": 1
					}
				},
				{
					"label": "Deliveries",
					"doctype": "Delivery Note",
					"filters": {
						"docstatus": 1
					}
				}
			],
			"actions": [
				{
					"label": "New item",
					"doctype": "Item",
					"create": true
				},
				{
					"label": "Stock entry",
					"doctype": "Stock Entry",
					"create": true
				},
				{
					"label": "Stock balance",
					"doctype": "Item",
					"route": "query-report/Stock Balance"
				}
			]
		},
		"Accounts": {
			"title": "Accounting",
			"icon": "wallet",
			"subtitle": "Invoices, payments and reports",
			"figures": [
				{
					"label": "Unpaid sales invoices",
					"doctype": "Sales Invoice",
					"filters": {
						"docstatus": 1,
						"outstanding_amount": [
							">",
							0
						]
					}
				},
				{
					"label": "Unpaid bills",
					"doctype": "Purchase Invoice",
					"filters": {
						"docstatus": 1,
						"outstanding_amount": [
							">",
							0
						]
					}
				},
				{
					"label": "Payments",
					"doctype": "Payment Entry",
					"filters": {
						"docstatus": 1
					}
				},
				{
					"label": "Journal entries",
					"doctype": "Journal Entry",
					"filters": {
						"docstatus": 1
					}
				}
			],
			"actions": [
				{
					"label": "New payment",
					"doctype": "Payment Entry",
					"create": true
				},
				{
					"label": "Journal entry",
					"doctype": "Journal Entry",
					"create": true
				},
				{
					"label": "General ledger",
					"doctype": "Sales Invoice",
					"route": "query-report/General Ledger"
				},
				{
					"label": "Profit and loss",
					"doctype": "Sales Invoice",
					"route": "query-report/Profit and Loss Statement"
				}
			]
		},
		"CRM": {
			"title": "CRM",
			"icon": "target",
			"subtitle": "Leads, deals and follow-ups",
			"figures": [
				{
					"label": "Leads",
					"doctype": "Lead",
					"filters": {}
				},
				{
					"label": "Opportunities",
					"doctype": "Opportunity",
					"filters": {}
				},
				{
					"label": "CRM leads",
					"doctype": "CRM Lead",
					"filters": {}
				},
				{
					"label": "CRM deals",
					"doctype": "CRM Deal",
					"filters": {}
				}
			],
			"actions": [
				{
					"label": "New lead",
					"doctype": "Lead",
					"create": true
				},
				{
					"label": "Open CRM app",
					"doctype": "Lead",
					"route": "/crm"
				}
			]
		},
		"Projects": {
			"title": "Projects",
			"icon": "layers",
			"subtitle": "Projects, tasks and time",
			"figures": [
				{
					"label": "Open projects",
					"doctype": "Project",
					"filters": {
						"status": "Open"
					}
				},
				{
					"label": "Open tasks",
					"doctype": "Task",
					"filters": {
						"status": [
							"in",
							[
								"Open",
								"Working"
							]
						]
					}
				},
				{
					"label": "Completed tasks",
					"doctype": "Task",
					"filters": {
						"status": "Completed"
					}
				},
				{
					"label": "Timesheets",
					"doctype": "Timesheet",
					"filters": {}
				}
			],
			"actions": [
				{
					"label": "New project",
					"doctype": "Project",
					"create": true
				},
				{
					"label": "New task",
					"doctype": "Task",
					"create": true
				}
			]
		},
		"Support": {
			"title": "Support",
			"icon": "life",
			"subtitle": "Customer tickets",
			"figures": [
				{
					"label": "Tickets",
					"doctype": "HD Ticket",
					"filters": {}
				},
				{
					"label": "Urgent tickets",
					"doctype": "HD Ticket",
					"filters": {
						"priority": "Urgent"
					}
				}
			],
			"actions": [
				{
					"label": "New ticket",
					"doctype": "HD Ticket",
					"create": true
				},
				{
					"label": "Open Helpdesk",
					"doctype": "HD Ticket",
					"route": "/helpdesk"
				}
			]
		},
		"Manufacturing": {
			"title": "Manufacturing",
			"icon": "layers",
			"subtitle": "Bills of materials, work orders and job cards",
			"figures": [
				{
					"label": "Bills of materials",
					"doctype": "BOM",
					"filters": {
						"is_active": 1
					}
				},
				{
					"label": "Work orders in progress",
					"doctype": "Work Order",
					"filters": {
						"docstatus": 1,
						"status": [
							"in",
							[
								"Not Started",
								"In Process"
							]
						]
					}
				},
				{
					"label": "Open job cards",
					"doctype": "Job Card",
					"filters": {
						"status": [
							"in",
							[
								"Open",
								"Work In Progress"
							]
						]
					}
				},
				{
					"label": "Production plans",
					"doctype": "Production Plan",
					"filters": {
						"docstatus": 1
					}
				}
			],
			"actions": [
				{
					"label": "New BOM",
					"doctype": "BOM",
					"create": true
				},
				{
					"label": "New work order",
					"doctype": "Work Order",
					"create": true
				},
				{
					"label": "Production plan",
					"doctype": "Production Plan",
					"create": true
				}
			]
		},
		"Assets": {
			"title": "Assets",
			"icon": "box",
			"subtitle": "Equipment and maintenance",
			"figures": [
				{
					"label": "Assets",
					"doctype": "Asset",
					"filters": {}
				},
				{
					"label": "Asset categories",
					"doctype": "Asset Category",
					"filters": {}
				},
				{
					"label": "Repairs",
					"doctype": "Asset Repair",
					"filters": {}
				}
			],
			"actions": [
				{
					"label": "New asset",
					"doctype": "Asset",
					"create": true
				}
			]
		},
		"Quality": {
			"title": "Quality",
			"icon": "target",
			"subtitle": "Inspections and procedures",
			"figures": [
				{
					"label": "Inspections",
					"doctype": "Quality Inspection",
					"filters": {}
				},
				{
					"label": "Goals",
					"doctype": "Quality Goal",
					"filters": {}
				},
				{
					"label": "Reviews",
					"doctype": "Quality Review",
					"filters": {}
				}
			],
			"actions": [
				{
					"label": "New inspection",
					"doctype": "Quality Inspection",
					"create": true
				}
			]
		},
		"POS": {
			"title": "Point of sale",
			"icon": "cart",
			"subtitle": "Counter selling",
			"figures": [
				{
					"label": "POS profiles",
					"doctype": "POS Profile",
					"filters": {}
				},
				{
					"label": "POS invoices",
					"doctype": "Sales Invoice",
					"filters": {
						"is_pos": 1,
						"docstatus": 1
					}
				},
				{
					"label": "Open shifts",
					"doctype": "POS Opening Shift",
					"filters": {
						"status": "Open"
					}
				}
			],
			"actions": [
				{
					"label": "Open POS",
					"doctype": "Sales Invoice",
					"route": "/pos"
				}
			]
		},
		"Admin": {
			"title": "Administration",
			"icon": "users",
			"subtitle": "Users, settings and integrations",
			"figures": [
				{
					"label": "Users",
					"doctype": "User",
					"filters": {
						"enabled": 1
					}
				},
				{
					"label": "Roles",
					"doctype": "Role",
					"filters": {}
				},
				{
					"label": "Error logs",
					"doctype": "Error Log",
					"filters": {}
				}
			],
			"actions": [
				{
					"label": "New user",
					"doctype": "User",
					"create": true
				},
				{
					"label": "System settings",
					"doctype": "User",
					"route": "system-settings"
				}
			]
		}
	};

	const ALIAS = {
		"People": "HR",
		"HR Setup": "HR",
		"Human Resource": "HR",
		"Leaves": "Leaves",
		"Payroll": "Payroll",
		"Shift & Attendance": "Attendance",
		"Attendance": "Attendance",
		"Expenses": "Expenses",
		"Expense Claims": "Expenses",
		"Recruitment": "Recruitment",
		"Performance": "Performance",
		"Tenure": "Tenure",
		"Employee Lifecycle": "Tenure",
		"Selling": "Selling",
		"Buying": "Buying",
		"Subcontracting": "Buying",
		"Stock": "Stock",
		"Invoicing": "Accounts",
		"Financial Reports": "Accounts",
		"Accounts": "Accounts",
		"Payments": "Accounts",
		"CRM": "CRM",
		"Frappe CRM": "CRM",
		"Projects": "Projects",
		"Project": "Projects",
		"Support": "Support",
		"Helpdesk": "Support",
		"Manufacturing": "Manufacturing",
		"Assets": "Assets",
		"Asset": "Assets",
		"Quality": "Quality",
		"POS": "POS",
		"Point of Sale": "POS",
		"POSNext": "POS",
		"Users": "Admin",
		"Build": "Admin",
		"Integrations": "Admin",
		"Website": "Admin",
		"ERPNext Settings": "Admin",
		"Home": "HR",
		"Welcome Workspace": "HR"
	};

	window.ik_config = { BRAND, FIGURES, SHORTCUTS, MENU, MODULES, ALIAS };
})();
