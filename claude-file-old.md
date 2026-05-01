# Painting Job Work Subcontracting — Application Specification

> **Purpose:** Complete specification for building a painting job work subcontracting
> demo on ERPNext 16.x. This document captures the business scenario, architecture,
> ERPNext APIs used, implementation details, test cases, known pitfalls, and
> environment setup — everything needed to recreate the application from scratch.

---

## 1. Business Scenario

You are a **job work subcontractor** who provides **chair painting services**.

**Flow:**
1. Customer (ABC Furniture Ltd) sends raw unpainted chairs via Delivery Challan
2. You paint them in your workshop
3. You return the painted chairs to the customer
4. You invoice **only for the painting service** — the raw material belongs to the customer throughout

**Key business rules:**
- Raw material ownership never transfers — customer-provided items have zero cost to the subcontractor
- The invoice bills for the service item, not the finished good or raw material
- The subcontractor tracks the full lifecycle: receive → produce → deliver → return
- Partial receives, partial manufacturing, and raw material returns are all supported

---

## 2. Technology Stack

| Component | Version | Notes |
|-----------|---------|-------|
| ERPNext | 16.10.1 | Open-source ERP, installed as a Frappe app |
| Frappe Framework | 16.12.0 | Full-stack Python/JS web framework |
| Python | >=3.14, <3.15 | **Intentional** — Frappe v16 requires 3.14+ (not a typo) |
| Node.js | >=24 | Required by Frappe v16 for asset building |
| MariaDB | 10.11+ | Primary database |
| Redis | 7.0+ | Cache (port 11000) and queue (port 13000) via bench |
| Bench CLI | 5.29+ | Frappe's command-line tool for managing sites and apps |

**OS:** Developed/tested on Windows 11 + WSL2 (Ubuntu 24.04). Can also run on native Linux or Docker.

---

## 3. ERPNext Modules & Doctypes Used

### Selling Module
- **Quotation** — Customer enquiry response with service item, rate, qty, T&C
- **Sales Order** — Customer PO acceptance with `is_subcontracted=1` flag; links service item to finished good via `fg_item` and `fg_item_qty` fields on Sales Order Item

### Subcontracting Module
- **Subcontracting Inward Order (SCiO)** — Central orchestration document created from Sales Order. Contains three child tables:
  - `items` — Finished goods (Painted Chair) with BOM reference
  - `received_items` — Raw materials to receive (Raw Chair, flagged `is_customer_provided_item`)
  - `service_items` — Service items (Chair Painting Service)
- **Subcontracting BOM** — Links a finished good to a service item (separate from manufacturing BOM)

### Stock Module
- **Stock Entry** — Used with multiple purposes:
  - `"Receive from Customer"` — Inward DC for customer-provided raw material
  - `"Manufacture"` — Consumes raw material, produces finished good
  - `"Subcontracting Delivery"` — Returns finished goods to customer
  - `"Return Raw Material to Customer"` — Returns unused raw material
- **Warehouse** — Two warehouses: customer's material warehouse and subcontractor's workshop
- **Item** — Three items with specific flags (see Master Data section)

### Manufacturing Module
- **Work Order** — Created from SCiO, linked to BOM, tracks production
- **BOM** — Bill of Materials: 1× Raw Chair → 1× Painted Chair

### Accounts Module
- **Sales Invoice** — Created from Sales Order, bills only the service item

---

## 4. Master Data Specification

All master data is created by `setup_master_data.py:setup_all()`.

### Customer
```python
{
    "doctype": "Customer",
    "customer_name": "ABC Furniture Ltd",
    "customer_type": "Company",
    "customer_group": <from Selling Settings or first available>,
    "territory": <from Selling Settings or first available>,
}
```

### Warehouses
```python
# Customer's material warehouse (linked to customer)
{
    "doctype": "Warehouse",
    "warehouse_name": "ABC Furniture Warehouse",
    "company": COMPANY,
    "customer": "ABC Furniture Ltd",  # Important: links warehouse to customer
}

# Subcontractor's workshop
{
    "doctype": "Warehouse",
    "warehouse_name": "Painting Workshop",
    "company": COMPANY,
}
```

### Items
```python
# 1. Raw Chair — customer-provided raw material
{
    "doctype": "Item",
    "item_code": "Raw Chair",
    "item_group": "Raw Material",
    "stock_uom": "Nos",
    "is_stock_item": 1,
    "is_purchase_item": 0,             # Not purchased — customer provides it
    "is_customer_provided_item": 1,     # CRITICAL flag
    "customer": "ABC Furniture Ltd",    # Linked to specific customer
}

# 2. Painted Chair — finished good
{
    "doctype": "Item",
    "item_code": "Painted Chair",
    "item_group": "Finished Goods",
    "stock_uom": "Nos",
    "is_stock_item": 1,
    "is_sub_contracted_item": 1,        # CRITICAL flag for subcontracting
}

# 3. Chair Painting Service — what we invoice
{
    "doctype": "Item",
    "item_code": "Chair Painting Service",
    "item_group": "Services",
    "stock_uom": "Nos",
    "is_stock_item": 0,                 # Non-stock service item
}
```

### BOM (Bill of Materials)
```python
{
    "doctype": "BOM",
    "item": "Painted Chair",
    "quantity": 1,
    "is_active": 1,
    "is_default": 1,
    "currency": "INR",
    "items": [{"item_code": "Raw Chair", "qty": 1, "rate": 0}],  # Zero cost — customer-provided
}
```

### Subcontracting BOM
```python
{
    "doctype": "Subcontracting BOM",
    "finished_good": "Painted Chair",
    "finished_good_bom": "BOM-Painted Chair-001",  # Reference to manufacturing BOM
    "service_item": "Chair Painting Service",
    "is_active": 1,
}
```

### Item Groups
The setup must ensure these Item Groups exist: `"Raw Material"`, `"Finished Goods"`, `"Services"`. They may not exist if the setup wizard was skipped. Create them under the root Item Group.

### Terms and Conditions
```python
{
    "doctype": "Terms and Conditions",
    "title": "Painting Job Work Terms",
    "terms": "<HTML content with job work T&C>",
}
```

---

## 5. Document Flow (8 Steps)

```
Quotation (INR 150/chair × 10)
    │
    ▼
Sales Order (is_subcontracted=1, PO: CUST-PO-2026-001)
    │
    ├──────────────────────────────────┐
    ▼                                  ▼
Subcontracting Inward Order        Sales Invoice
    │                              (Service billing only)
    ├─► Stock Entry: Receive from Customer
    │       (10 Raw Chairs IN → ABC Furniture Warehouse)
    │
    ├─► Work Order (BOM-Painted Chair-001)
    │       │
    │       └─► Stock Entry: Manufacture
    │              (10 Raw Chairs OUT, 10 Painted Chairs IN → Painting Workshop)
    │
    └─► Stock Entry: Subcontracting Delivery
            (10 Painted Chairs OUT from Painting Workshop)
```

### Step 1: Quotation
```python
quotation = frappe.get_doc({
    "doctype": "Quotation",
    "quotation_to": "Customer",
    "party_name": "ABC Furniture Ltd",
    "company": COMPANY,
    "transaction_date": today(),
    "valid_till": add_days(today(), 30),
    "currency": "INR",
    "tc_name": "Painting Job Work Terms",
    "items": [{
        "item_code": "Chair Painting Service",
        "qty": 10,
        "rate": 150,
        "uom": "Nos",
        "fg_item": "Painted Chair",       # Links service to finished good
        "fg_item_qty": 10,
    }],
})
quotation.insert(ignore_permissions=True)
quotation.submit()
```

### Step 2: Sales Order
```python
so = frappe.get_doc({
    "doctype": "Sales Order",
    "customer": "ABC Furniture Ltd",
    "company": COMPANY,
    "transaction_date": today(),
    "delivery_date": add_days(today(), 15),
    "currency": "INR",
    "is_subcontracted": 1,              # CRITICAL: enables subcontracting flow
    "po_no": "CUST-PO-2026-001",
    "items": [{
        "item_code": "Chair Painting Service",
        "qty": 10,
        "rate": 150,
        "warehouse": "Painting Workshop - {ABBR}",
        "fg_item": "Painted Chair",      # Links service to FG
        "fg_item_qty": 10,
    }],
})
so.insert(ignore_permissions=True)
so.submit()
```

### Step 3: Subcontracting Inward Order (SCiO)
```python
from erpnext.selling.doctype.sales_order.sales_order import make_subcontracting_inward_order

scio = make_subcontracting_inward_order(so.name)
scio.customer_warehouse = "ABC Furniture Warehouse - {ABBR}"
scio.items[0].delivery_warehouse = "Painting Workshop - {ABBR}"
scio.insert(ignore_permissions=True)
scio.submit()
```
**API:** `make_subcontracting_inward_order(source_name)` in `erpnext/selling/doctype/sales_order/sales_order.py` maps SO → SCiO. It auto-populates:
- `items` (finished goods from Subcontracting BOM)
- `received_items` (raw materials from manufacturing BOM)
- `service_items` (from SO items)

### Step 4: Receive Raw Material
```python
rm_in_data = scio.make_rm_stock_entry_inward()
rm_in = frappe.new_doc("Stock Entry").update(rm_in_data)
for item in rm_in.get("items"):
    item.basic_rate = 0  # Customer-provided, zero cost
rm_in.insert(ignore_permissions=True)
rm_in.submit()
```
**SCiO method:** `make_rm_stock_entry_inward()` creates Stock Entry data with purpose "Receive from Customer"
**After submit:** `scio.per_raw_material_received` updates (e.g., 100% for full qty)

### Step 5: Create Work Order
```python
wo_list = scio.make_work_order()  # Returns list of Work Order names
wo = frappe.get_doc("Work Order", wo_list[0])
wo.skip_transfer = 1  # RM already in workshop, no transfer needed
for req_item in wo.required_items:
    if not req_item.source_warehouse:
        req_item.source_warehouse = "Painting Workshop - {ABBR}"
wo.save(ignore_permissions=True)
wo.submit()
```
**SCiO method:** `make_work_order()` creates WOs linked to the SCiO with correct BOM

### Step 6: Manufacture
```python
from erpnext.manufacturing.doctype.work_order.work_order import make_stock_entry as make_stock_entry_from_wo

mfg_data = make_stock_entry_from_wo(wo.name, "Manufacture")
mfg = frappe.new_doc("Stock Entry").update(mfg_data)
mfg.insert(ignore_permissions=True)
mfg.submit()
```
**After submit:** Raw Chair consumed (OUT from customer warehouse), Painted Chair produced (IN to workshop)

### Step 7: Deliver to Customer
```python
scio.reload()
delivery_data = scio.make_subcontracting_delivery()
delivery = frappe.new_doc("Stock Entry").update(delivery_data)
delivery.insert(ignore_permissions=True)
delivery.submit()
```
**SCiO method:** `make_subcontracting_delivery()` creates Stock Entry with purpose "Subcontracting Delivery"
**After submit:** `scio.per_delivered` = 100%, `scio.status` = "Delivered"

### Step 8: Sales Invoice
```python
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice

si = make_sales_invoice(so.name)
si.insert(ignore_permissions=True)
si.submit()
```
**Result:** Invoice bills only Chair Painting Service (10 × INR 150 = INR 1,500)

---

## 6. Key ERPNext APIs

| API | Location | Purpose |
|-----|----------|---------|
| `make_subcontracting_inward_order(so_name)` | `erpnext/selling/doctype/sales_order/sales_order.py` | Creates SCiO from Sales Order |
| `make_sales_invoice(so_name)` | Same file | Creates Sales Invoice from Sales Order |
| `scio.make_rm_stock_entry_inward()` | `erpnext/subcontracting/doctype/subcontracting_inward_order/subcontracting_inward_order.py` | Creates "Receive from Customer" Stock Entry data |
| `scio.make_work_order()` | Same file | Creates Work Orders from SCiO |
| `scio.make_subcontracting_delivery()` | Same file | Creates "Subcontracting Delivery" Stock Entry data |
| `scio.make_rm_return()` | Same file | Creates "Return Raw Material to Customer" Stock Entry data |
| `make_stock_entry(wo_name, purpose)` | `erpnext/manufacturing/doctype/work_order/work_order.py` | Creates Stock Entry from Work Order |

---

## 7. SCiO Tracking Fields

The Subcontracting Inward Order tracks progress via these percentage fields:

| Field | Description |
|-------|-------------|
| `per_raw_material_received` | % of raw material received from customer |
| `per_raw_material_returned` | % of raw material returned to customer unused |
| `per_produced` | % of finished goods manufactured |
| `per_delivered` | % of finished goods delivered back to customer |
| `status` | Open → Ongoing → Delivered (based on above percentages) |

---

## 8. Test Cases

### TC-01: Complete End-to-End Flow (Happy Path)
**Input:** 10 chairs, INR 150/chair
**Steps:** All 8 steps sequentially
**Assertions:**
- Quotation: `docstatus=1`, `grand_total=1500`
- Sales Order: `is_subcontracted=1`, `fg_item="Painted Chair"`
- SCiO: linked to SO, Raw Chair is `is_customer_provided_item`, FG = Painted Chair
- Stock Entry (Receive): purpose = "Receive from Customer", `per_raw_material_received > 0`
- Work Order: `production_item="Painted Chair"`, linked to SCiO
- Stock Entry (Manufacture): purpose = "Manufacture", `produced_qty > 0`
- Stock Entry (Delivery): purpose = "Subcontracting Delivery", `per_delivered=100%`
- Sales Invoice: `grand_total=1500`, bills only Chair Painting Service
- SCiO final: `status="Delivered"`

### TC-02: Partial Receive and Manufacture
**Input:** 10 chairs ordered, receive 6 first, then 4
**Steps:**
1. Create SO + SCiO (standard)
2. Receive 6 chairs → assert `per_raw_material_received=60%`, status=Ongoing
3. Create Work Order → qty=6
4. Manufacture 6 → assert `produced_qty=6`
5. Receive remaining 4 → assert `per_raw_material_received=100%`

**Key technique for partial receive:**
```python
rm_in_data = scio.make_rm_stock_entry_inward()
rm_in = frappe.new_doc("Stock Entry").update(rm_in_data)
for item in rm_in.get("items"):
    item.qty = 6           # Override to partial qty
    item.basic_rate = 0
    item.transfer_qty = 6  # Must also set transfer_qty
```

### TC-03: Raw Material Return
**Input:** 10 chairs received, all returned before manufacturing
**Steps:**
1. Create SO + SCiO (standard)
2. Receive all 10 → assert `per_raw_material_received=100%`
3. Return all → assert `per_raw_material_returned > 0`

**Return API:**
```python
rm_return_data = scio.make_rm_return()
rm_return = frappe.new_doc("Stock Entry").update(rm_return_data)
rm_return.insert(ignore_permissions=True)
rm_return.submit()
```

---

## 9. File Structure

```
erpnext/subcontracting/painting_jobwork_demo/
├── __init__.py                          # Empty, makes it a Python package
├── setup_master_data.py                 # Creates all master data (idempotent)
├── test_painting_flow.py                # 8-step flow + TC runners + pytest class
├── delivery_challan_template.html       # Jinja print format for Stock Entries
├── delivery_challan_print_format.json   # Print Format fixture
├── README.md                            # Usage documentation
└── TEST_RESULTS.md                      # Test execution results
```

---

## 10. Implementation Notes

### Company & Abbreviation Resolution
The company and abbreviation are resolved at runtime from Global Defaults:
```python
COMPANY = frappe.db.get_single_value("Global Defaults", "default_company")
ABBR = frappe.get_cached_value("Company", COMPANY, "abbr")
```
Warehouse names include the abbreviation: `"Painting Workshop - {ABBR}"`.

### Idempotent Setup
`setup_all()` is fully idempotent — it checks `frappe.db.exists()` before creating each record and skips with `[OK]` messages if already present. This means it's safe to call repeatedly.

### Customer-Provided Items
The `is_customer_provided_item=1` flag on Raw Chair is essential. It tells ERPNext:
- This item is not purchased by the subcontractor
- Stock Entry "Receive from Customer" is the correct receipt mechanism
- The item has zero cost to the subcontractor (set `basic_rate=0` on receive)

### The `is_subcontracted` Flag
Setting `is_subcontracted=1` on the Sales Order is what enables the entire subcontracting flow. Without it, the "Make Subcontracting Inward Order" button won't appear.

### The `fg_item` / `fg_item_qty` Fields
On Sales Order Item (and Quotation Item), these fields link the service item to the finished good:
- `fg_item`: The finished good item code (e.g., "Painted Chair")
- `fg_item_qty`: The quantity of finished goods to produce

### Work Order `skip_transfer`
Set `wo.skip_transfer = 1` when raw material is already in the correct warehouse (received via SCiO). This skips the material transfer step in the manufacturing flow.

### Stock Entry `basic_rate`
For customer-provided items in "Receive from Customer" Stock Entries, set `basic_rate=0` on each item. This is required for valuation — the subcontractor incurs no material cost.

---

## 11. Delivery Challan Print Format

A Jinja HTML template (`delivery_challan_template.html`) that auto-renders based on Stock Entry purpose:

| Purpose | DC Type | Description |
|---------|---------|-------------|
| Receive from Customer | Inward DC | Raw material received for job work |
| Subcontracting Delivery | Outward DC | Finished goods returned after job work |
| Return Raw Material to Customer | Return DC | Unused raw material returned |

Register via: Setup → Print Format → New → DocType: Stock Entry, Format Type: Jinja

---

## 12. Known Issues & Workarounds

| Issue | Root Cause | Fix |
|-------|------------|-----|
| `Item Group: Finished Goods not found` | Setup wizard skipped, default groups missing | Add `ensure_item_groups()` to create Raw Material, Finished Goods, Services under root |
| `Lock wait timeout exceeded` on naming series | Stale MariaDB transactions | Restart MariaDB before running |
| `Unknown column 'tabContact.is_billing_contact'` | Schema not synced post-install | Run `bench migrate` after installing ERPNext |
| `bench run-tests` Fiscal Year overlap | Test harness auto-creates fixture records that conflict with site data | Use `bench execute` with standalone runner functions instead |
| Serialization error after `bench execute` | Bench tries to JSON-serialize return dict after Frappe context teardown | Harmless — ignore. Business logic completes before error |
| Python 3.14 requirement looks like a typo | It's intentional — Frappe v16 requires Python >=3.14 | Install from deadsnakes PPA: `sudo add-apt-repository ppa:deadsnakes/ppa` |

---

## 13. Environment Setup (WSL2)

### Install Dependencies
```bash
# System packages
sudo apt-get install -y git python3.14 python3.14-dev python3.14-venv \
  mariadb-server redis-server nodejs npm pkg-config libffi-dev \
  libmariadb-dev wkhtmltopdf

# Enable npm corepack for yarn
sudo corepack enable
npm install -g yarn

# Install bench
pip install frappe-bench
```

### Initialize Bench
```bash
bench init ~/frappe-bench --python python3.14 --frappe-branch version-16
cd ~/frappe-bench
```

### Install ERPNext from Local Copy
```bash
# If network-restricted, copy from Windows:
cp -r /mnt/c/path/to/erpnext-16.10.1 apps/erpnext
bench setup requirements
bench build
```

### Create Site
```bash
bench new-site erpnext.localhost --admin-password admin123 \
  --mariadb-root-password <your-mariadb-root-pw>
bench --site erpnext.localhost install-app erpnext
bench --site erpnext.localhost migrate
bench --site erpnext.localhost set-config allow_tests true
```

### Redis Ports
Bench manages its own Redis instances (not the system default):
- Cache: port 11000
- Queue: port 13000

Start them if bench's Procfile isn't running:
```bash
redis-server --port 11000 --daemonize yes --save '' --appendonly no
redis-server --port 13000 --daemonize yes --save '' --appendonly no
```

---

## 14. Running the Demo

### Setup Master Data
```bash
bench --site erpnext.localhost execute \
  erpnext.subcontracting.painting_jobwork_demo.setup_master_data.setup_all
```

### Run Full Flow (TC-01)
```bash
bench --site erpnext.localhost execute \
  erpnext.subcontracting.painting_jobwork_demo.test_painting_flow.run_full_flow
```

### Run TC-02 (Partial Receive)
```bash
bench --site erpnext.localhost execute \
  erpnext.subcontracting.painting_jobwork_demo.test_painting_flow.run_tc02
```

### Run TC-03 (Raw Material Return)
```bash
bench --site erpnext.localhost execute \
  erpnext.subcontracting.painting_jobwork_demo.test_painting_flow.run_tc03
```

### Cleanup
```bash
bench --site erpnext.localhost execute \
  erpnext.subcontracting.painting_jobwork_demo.setup_master_data.cleanup_all
```

---

## 15. Verified Test Results (2026-03-21)

| Test Case | Result | Documents Created |
|-----------|--------|-------------------|
| TC-01: Full 8-step flow | PASS ✅ | SAL-QTN-00001, SAL-ORD-00001, SCI-ORD-00001, MAT-STE-00001/00002/00003, MFG-WO-00001, ACC-SINV-00001 |
| TC-02: Partial receive (6/10 then 4/10) | PASS ✅ | SAL-ORD-00002, SCI-ORD-00002, MAT-STE-00004/00005/00006, MFG-WO-00002 |
| TC-03: Raw material return | PASS ✅ | SAL-ORD-00003, SCI-ORD-00003, MAT-STE-00007/00008 |

---

## 16. Future Phases

Once this core flow is validated, expand to:

1. **Manufacturing details** — Operations, workstations, job cards for multi-step painting (primer → base coat → finish coat)
2. **Accounting** — Cost center tracking for the painting workshop, job work profit & loss report
3. **India GST** — GST on job work services (SAC codes), e-Way Bill generation for Delivery Challans, HSN codes on items
4. **Quality Inspection** — Inspect raw chairs on receipt, inspect painted chairs before delivery
5. **Partial deliveries** — Ship painted chairs in batches as painting completes, partial invoicing
