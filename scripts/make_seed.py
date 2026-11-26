"""Generate data/seed.sql — the deterministic practice database every SQL card runs against.

Re-running produces byte-identical output (fixed RNG seed), so reference answers stay stable.
Tables are shaped after the patterns AE interviews use: order headers + line items + payments
(fan-out), an SCD2 history table, login days (gaps & islands), clickstream events
(sessionization, funnels), an employee hierarchy, and a CDC-style update log (dedup).
"""
import datetime as dt
import pathlib
import random

r = random.Random(42)
D = dt.date
out = []


def q(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return repr(v)
    return "'" + str(v).replace("'", "''") + "'"


def table(name, ddl, rows):
    out.append(f"CREATE TABLE {name} ({ddl});")
    for row in rows:
        out.append(f"INSERT INTO {name} VALUES ({', '.join(q(v) for v in row)});")


# customers ----------------------------------------------------------------
names = ["Aarav", "Bea", "Chen", "Diya", "Elif", "Farid", "Gita", "Hugo", "Ines", "Jon", "Kavya", "Liam"]
regions = ["North", "South", "East", "West"]
customers = []
for i, n in enumerate(names, 1):
    email = None if i in (4, 8, 11) else f"{n.lower()}@mail.com"
    customers.append((i, n, regions[(i - 1) % 4], email, (D(2025, 1, 1) + dt.timedelta(days=17 * i)).isoformat()))
table("customers", "customer_id INTEGER PRIMARY KEY, name TEXT, region TEXT, email TEXT, signup_date TEXT", customers)

# products -----------------------------------------------------------------
products = [(1, "Laptop", "Electronics", 1200.0), (2, "Monitor", "Electronics", 300.0), (3, "Desk", "Furniture", 450.0),
            (4, "Chair", "Furniture", 150.0), (5, "Pen set", "Office", 20.0), (6, "Notebook", "Office", 8.0),
            (7, "Headset", "Electronics", 90.0), (8, "Lamp", "Furniture", 60.0)]
table("products", "product_id INTEGER PRIMARY KEY, name TEXT, category TEXT, price REAL", products)

# orders / order_items / payments -----------------------------------------
days = sorted(r.sample(range(0, 181), 40))
orders, items, payments = [], [], []
pid = 1
for oid, d in enumerate(days, 1):
    cust = r.randint(1, 10)
    status = r.choice(["completed"] * 5 + ["cancelled", "returned"])
    odate = D(2026, 1, 1) + dt.timedelta(days=d)
    orders.append((oid, cust, odate.isoformat(), status))
    total = 0.0
    for prod in r.sample(range(1, 8), r.randint(1, 3)):
        qty = r.randint(1, 3)
        price = products[prod - 1][3]
        items.append((oid, prod, qty, price))
        total += qty * price
    if status != "cancelled" and r.random() > 0.12:  # some orders never paid
        parts = [total] if r.random() < 0.6 else [round(total * 0.5, 2), round(total * 0.5, 2)]
        if r.random() < 0.15:  # partially paid
            parts = parts[:1] if len(parts) > 1 else [round(total * 0.4, 2)]
        for k, amt in enumerate(parts):
            payments.append((pid, oid, amt, (odate + dt.timedelta(days=k * 7)).isoformat()))
            pid += 1
table("orders", "order_id INTEGER PRIMARY KEY, customer_id INTEGER, order_date TEXT, status TEXT", orders)
table("order_items", "order_id INTEGER, product_id INTEGER, qty INTEGER, unit_price REAL", items)
table("payments", "payment_id INTEGER PRIMARY KEY, order_id INTEGER, amount REAL, paid_at TEXT", payments)

# blocked list with a NULL (the NOT IN trap) --------------------------------
table("blocked_customers", "customer_id INTEGER", [(3,), (7,), (None,)])

# SCD2 customer segment history ---------------------------------------------
segs = ["Bronze", "Silver", "Gold"]
hist = []
for c in range(1, 13):
    start, level = D(2025, 1, 1), r.randint(0, 1)
    changes = sorted(r.sample(range(30, 170), r.randint(0, 2)))
    for ch in changes:
        end = D(2026, 1, 1) + dt.timedelta(days=ch)
        hist.append((c, segs[level], start.isoformat(), end.isoformat()))
        start, level = end, min(2, level + 1)
    hist.append((c, segs[level], start.isoformat(), None))
table("customer_history", "customer_id INTEGER, segment TEXT, valid_from TEXT, valid_to TEXT", hist)

# logins: streaks with gaps --------------------------------------------------
logins = []
for u in range(1, 9):
    day = D(2026, 1, 1) + dt.timedelta(days=r.randint(0, 20))
    for _ in range(r.randint(3, 5)):
        for k in range(r.randint(1, 6)):
            logins.append((u, (day + dt.timedelta(days=k)).isoformat()))
        day += dt.timedelta(days=k + r.randint(2, 25))
logins = sorted(set(logins))
table("logins", "user_id INTEGER, login_date TEXT", logins)

# events: clickstream with session gaps and a view→cart→purchase funnel --------
events = []
for u in range(1, 11):
    t = dt.datetime(2026, 3, 1, 8, 0) + dt.timedelta(hours=r.randint(0, 48))
    for _ in range(r.randint(2, 4)):  # sessions
        steps = ["view"] * r.randint(1, 3)
        if r.random() < 0.7:
            steps.append("cart")
            if r.random() < 0.6:
                steps.append("purchase")
        for s in steps:
            events.append((u, t.strftime("%Y-%m-%d %H:%M:%S"), s))
            t += dt.timedelta(minutes=r.randint(1, 12))
        t += dt.timedelta(minutes=r.randint(35, 600))
table("events", "user_id INTEGER, event_time TEXT, event_name TEXT", sorted(events))

# employees: hierarchy + salary ties ------------------------------------------
employees = [(1, "Asha", None, "Exec", 300000), (2, "Bram", 1, "Data", 180000), (3, "Cyra", 1, "Sales", 170000),
             (4, "Dev", 2, "Data", 140000), (5, "Esme", 2, "Data", 140000), (6, "Femi", 2, "Data", 120000),
             (7, "Goran", 3, "Sales", 110000), (8, "Hana", 3, "Sales", 175000), (9, "Ivo", 4, "Data", 95000),
             (10, "Jia", 4, "Data", 150000), (11, "Kofi", 7, "Sales", 90000), (12, "Lena", 7, "Sales", 90000)]
table("employees", "emp_id INTEGER PRIMARY KEY, name TEXT, manager_id INTEGER, dept TEXT, salary INTEGER", employees)

# CDC-style update log: several versions per customer, one exact-timestamp tie ----
updates = []
for c in range(1, 7):
    ts = dt.datetime(2026, 2, 1, 9, 0) + dt.timedelta(hours=c)
    for v in range(r.randint(1, 3)):
        updates.append((c, f"user{c}.v{v + 1}@mail.com", ts.strftime("%Y-%m-%d %H:%M:%S"), v + 1))
        ts += dt.timedelta(hours=r.randint(1, 30))
updates.append((2, "user2.late@mail.com", [u for u in updates if u[0] == 2][-1][2], 99))  # tie on updated_at → break by version
table("customer_updates", "customer_id INTEGER, email TEXT, updated_at TEXT, version INTEGER", updates)

path = pathlib.Path(__file__).resolve().parent.parent / "data" / "seed.sql"
path.write_text("\n".join(out) + "\n")
print(f"wrote {path} ({len(out)} statements)")
