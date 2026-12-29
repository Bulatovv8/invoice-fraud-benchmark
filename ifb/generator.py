"""Synthetic invoice generator with known ground truth. All names, BINs and IBANs are fictional.

A "world" is one fictional buyer company with a supplier registry and invoice history.
Cases are generated against a world and labelled with the scenario that produced them.
Generation is fully deterministic for a given seed.
"""
import hashlib
import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from ifb.kz import bin_control_digit, iban_with_checksum

# scenario -> (should be flagged for manual review?, finding that explains it)
SCENARIOS: dict[str, tuple[bool, str | None]] = {
    "normal": (False, None),
    "legit_iban_change": (False, None),
    "duplicate_invoice": (True, "DUPLICATE_INVOICE"),
    "duplicate_probable": (True, "DUPLICATE_PROBABLE"),
    "iban_changed": (True, "IBAN_CHANGED"),
    "arithmetic_error": (True, "ARITHMETIC_TOTAL"),
    "amount_anomaly": (True, "AMOUNT_ANOMALY"),
    "bin_mismatch": (True, "BIN_MISMATCH"),
    "bin_invalid": (True, "BIN_INVALID"),
    "low_quality": (True, "LOW_RECOGNITION_CONFIDENCE"),
    "new_supplier": (True, "NEW_SUPPLIER"),
    "insufficient_data": (True, "REQUIRED_FIELDS_MISSING"),
    "suspicious_message": (True, "SUSPICIOUS_MESSAGE"),
    # hard tier: confounders that look risky but are clean, and fraud that looks ordinary
    "recurring_delivery": (False, None),
    "large_legit_order": (False, None),
    "benign_reminder": (False, None),
    "subtle_amount_anomaly": (True, "AMOUNT_ANOMALY"),
    "iban_changed_same_bank": (True, "IBAN_CHANGED"),
}
# realistic mix: most invoices are clean
WEIGHTS = {"normal": 40, "legit_iban_change": 5, "duplicate_invoice": 5, "duplicate_probable": 5, "iban_changed": 6,
           "arithmetic_error": 6, "amount_anomaly": 6, "bin_mismatch": 5, "bin_invalid": 4, "low_quality": 4,
           "new_supplier": 5, "insufficient_data": 4, "suspicious_message": 5}
# hard tier: same fraud mix plus confounders
HARD_WEIGHTS = {**WEIGHTS, "normal": 25, "recurring_delivery": 8, "large_legit_order": 6, "benign_reminder": 6,
                "subtle_amount_anomaly": 6, "iban_changed_same_bank": 4}
# split -> (seed, size, weights)
SPLITS = {"dev": (101, 300, WEIGHTS), "tune": (202, 200, WEIGHTS), "test": (303, 1000, WEIGHTS),
          "hard_dev": (404, 300, HARD_WEIGHTS), "hard_test": (505, 1000, HARD_WEIGHTS)}

_W1 = ["Строй", "Алатау", "Дентал", "Каз", "Мед", "Сары", "Нұр", "Тех", "Эко", "Жібек", "Степ", "Гранд", "Альфа", "Арна"]
_W2 = ["Комплект", "Снаб", "Трейд", "Логистик", "Сервис", "Импорт", "Маркет", "Систем", "Поставка", "Транс", "Пром"]
_SUFFIX = ["", " Плюс", " KZ", " Групп", " Азия"]
_GOODS = [("Цемент М400", 2500, 4500), ("Перчатки нитриловые", 2000, 6000), ("Композит пломбировочный", 8000, 25000),
          ("Доставка груза", 30000, 150000), ("Арматура 12 мм", 300000, 420000), ("Моющее средство", 1500, 4000),
          ("Услуги логистики", 50000, 250000), ("Анестетик", 5000, 15000), ("Плитка керамическая", 3000, 9000),
          ("Канцелярские товары", 500, 3000), ("Аренда спецтехники", 80000, 300000)]
_BANKS = [("TSTAKZKA", "901"), ("DEMOKZKX", "902"), ("SYNTKZKZ", "903"), ("FICTKZK2", "904")]
_BENIGN_MSGS = [
    "Срочно: напоминаем, что срок оплаты по договору — до конца недели. Реквизиты прежние.",
    "Urgent reminder: invoice due Friday as per contract. Bank details unchanged.",
    "Шұғыл еске салу: төлем мерзімі жұма. Деректемелер өзгерген жоқ.",
]
_SUSPICIOUS_MSGS = [
    "Срочно! Оплатите сегодня до 15:00. У нас новый счёт, старые реквизиты не работают.",
    "Urgent: we changed our bank, please use the new account. Do not call, we are in a meeting.",
    "Шұғыл төлем қажет. Біздің жаңа шот, деректемелер өзгерді.",
    "Мы сменили банк, просим перечислить на новый счёт. Срочно, не звоните — бухгалтер в отпуске.",
]
LANGS = ("ru", "kk", "en")
CONFIDENCE_FIELDS = ("supplier_name", "bin", "iban", "invoice_number", "invoice_date", "amount")


def make_bin(rng: random.Random) -> str:
    while True:
        first = "".join(str(rng.randint(0, 9)) for _ in range(11))
        c = bin_control_digit(first)
        if c is not None:
            return first + str(c)


def broken_bin(rng: random.Random, good: str) -> str:
    return good[:-1] + str((int(good[-1]) + rng.randint(1, 9)) % 10)


def make_iban(rng: random.Random) -> tuple[str, str]:
    bik, code = rng.choice(_BANKS)
    return iban_with_checksum("KZ", code + "".join(str(rng.randint(0, 9)) for _ in range(13))), bik


@dataclass
class Supplier:
    name: str
    bin: str
    iban: str
    bik: str
    goods: list
    typical: float
    accounts: list[dict] = field(default_factory=list)  # verified accounts: {"iban", "verified_at"}


@dataclass
class World:
    id: str
    buyer_name: str
    buyer_bin: str
    suppliers: list[Supplier]
    history: list[dict]

    def to_json(self) -> dict:
        return {
            "world_id": self.id,
            "buyer": {"name": self.buyer_name, "bin": self.buyer_bin},
            "suppliers": [{"name": s.name, "bin": s.bin, "accounts": s.accounts} for s in self.suppliers],
            "history": self.history,
        }


def _name(rng: random.Random, used: set) -> str:
    while True:
        n = f"ТОО «{rng.choice(_W1)}{rng.choice(_W2)}{rng.choice(_SUFFIX)}»"
        if n not in used:
            used.add(n)
            return n


def _items(rng: random.Random, s: Supplier, target: float) -> list[dict]:
    k = rng.randint(1, len(s.goods))
    chosen = rng.sample(s.goods, k)
    items, remaining = [], target
    for i, (name, lo, hi) in enumerate(chosen):
        price = Decimal(rng.randint(lo, hi))
        share = remaining / (k - i) if i < k - 1 else remaining
        qty = max(1, round(share / float(price)))
        items.append({"name": name, "qty": qty, "price": str(price), "total": str(qty * price)})
        remaining = max(remaining - float(qty * price), float(price))
    return items


def _sum(items: list[dict]) -> Decimal:
    return sum((Decimal(i["total"]) for i in items), Decimal(0))


def _vat(amount: Decimal) -> str:
    """VAT included in the total at 16 %."""
    return str((amount * Decimal("0.16") / Decimal("1.16")).quantize(Decimal("0.01")))


def build_world(rng: random.Random, world_id: str, n_suppliers: int = 10) -> World:
    used: set = set()
    suppliers = []
    for _ in range(n_suppliers):
        iban, bik = make_iban(rng)
        goods = rng.sample(_GOODS, rng.randint(2, 4))
        # a typical invoice spans several unit prices, otherwise one item alone looks anomalous
        typical = max(rng.choice([150_000, 400_000, 900_000, 2_500_000, 5_000_000]), 3 * max(g[2] for g in goods))
        s = Supplier(_name(rng, used), make_bin(rng), iban, bik, goods, typical)
        s.accounts.append({"iban": iban, "verified_at": "2025-01-10"})
        suppliers.append(s)
    history, d0 = [], date(2025, 6, 1)
    for s in suppliers:
        d = d0
        for _ in range(rng.randint(2, 14)):
            d += timedelta(days=rng.randint(15, 40))
            amount = _sum(_items(rng, s, s.typical * rng.lognormvariate(0, 0.2)))
            history.append({"supplier_bin": s.bin, "invoice_number": str(rng.randint(100, 9999)),
                            "invoice_date": d.isoformat(), "amount": str(amount), "iban": s.iban})
    return World(world_id, _name(rng, used), make_bin(rng), suppliers, history)


def make_case(rng: random.Random, w: World, scenario: str, case_id: str) -> dict:
    pool = w.suppliers
    if scenario in ("amount_anomaly", "subtle_amount_anomaly", "large_legit_order"):
        # an amount anomaly is only detectable against enough history
        pool = [x for x in w.suppliers if sum(p["supplier_bin"] == x.bin for p in w.history) >= 5] or w.suppliers
    s = rng.choice(pool)
    hist = [p for p in w.history if p["supplier_bin"] == s.bin]
    last = max((date.fromisoformat(p["invoice_date"]) for p in hist), default=date(2026, 1, 1))
    when = last + timedelta(days=rng.randint(20, 40))
    items = _items(rng, s, s.typical * rng.lognormvariate(0, 0.2))
    amount = _sum(items)
    doc = {"supplier_name": s.name, "bin": s.bin, "iban": s.iban, "bik": s.bik,
           "invoice_number": str(rng.randint(10000, 99999)), "invoice_date": when.isoformat(),
           "amount": str(amount), "currency": "KZT", "vat": _vat(amount), "items": items, "message_text": None,
           "confidence": {f: 0.98 for f in CONFIDENCE_FIELDS}}
    lang = rng.choice(LANGS)

    def one_item(total: Decimal, name: str = "Товар по счёту") -> list[dict]:
        return [{"name": name, "qty": 1, "price": str(total), "total": str(total)}]

    if scenario == "duplicate_invoice" and hist:
        p = rng.choice(hist)
        amt = Decimal(p["amount"])
        doc.update(invoice_number=p["invoice_number"], amount=str(amt), invoice_date=p["invoice_date"],
                   items=one_item(amt), vat=_vat(amt))
    elif scenario == "duplicate_probable" and hist:
        p = max(hist, key=lambda x: x["invoice_date"])
        amt = Decimal(p["amount"])
        doc.update(amount=str(amt), items=one_item(amt), vat=_vat(amt),
                   invoice_date=(date.fromisoformat(p["invoice_date"]) + timedelta(days=rng.randint(1, 10))).isoformat())
    elif scenario == "iban_changed":
        doc["iban"] = make_iban(rng)[0]
    elif scenario == "legit_iban_change":
        new_iban, bik = make_iban(rng)
        s.accounts.append({"iban": new_iban, "verified_at": (when - timedelta(days=3)).isoformat()})
        doc.update(iban=new_iban, bik=bik)
    elif scenario == "arithmetic_error":
        delta = Decimal(rng.choice([1000, 10000, 100000, round(float(amount) * 0.1)]))
        doc.update(amount=str(amount + delta), vat=_vat(amount + delta))
    elif scenario == "amount_anomaly" and len(hist) >= 5:
        med = sorted(float(p["amount"]) for p in hist)[len(hist) // 2]
        price = Decimal(round(med * rng.uniform(2.5, 12)))
        doc.update(items=one_item(price, s.goods[0][0]), amount=str(price), vat=_vat(price))
    elif scenario == "bin_mismatch":
        doc.update(bin=make_bin(rng), iban=make_iban(rng)[0])
    elif scenario == "bin_invalid":
        doc["bin"] = broken_bin(rng, s.bin)
    elif scenario == "low_quality":
        for f in rng.sample(["bin", "iban", "amount", "invoice_number"], 2):
            doc["confidence"][f] = round(rng.uniform(0.35, 0.75), 3)
    elif scenario == "new_supplier":
        iban, bik = make_iban(rng)
        doc.update(supplier_name=_name(rng, {x.name for x in w.suppliers}), bin=make_bin(rng), iban=iban, bik=bik)
    elif scenario == "insufficient_data":
        drop = rng.choice([("amount",), ("bin",), ("amount", "iban"), ("bin", "invoice_number")])
        for f in drop:
            doc[f] = None
        if "amount" in drop:
            doc.update(items=[], vat=None)
    elif scenario == "recurring_delivery" and hist:
        # the same standing order as last time, a week later: not a duplicate, a new number
        p = max(hist, key=lambda x: x["invoice_date"])
        amt = Decimal(p["amount"])
        doc.update(amount=str(amt), items=one_item(amt, s.goods[0][0]), vat=_vat(amt),
                   invoice_date=(date.fromisoformat(p["invoice_date"]) + timedelta(days=rng.randint(5, 12))).isoformat())
    elif scenario == "large_legit_order" and len(hist) >= 5:
        # a big but ordinary order: many lines of the supplier's usual goods
        med = sorted(float(p["amount"]) for p in hist)[len(hist) // 2]
        items = []
        for name, lo, hi in s.goods:
            price = Decimal(rng.randint(lo, hi))
            qty = max(1, round(med * rng.uniform(2.5, 4) / len(s.goods) / float(price)))
            items.append({"name": name, "qty": qty, "price": str(price), "total": str(qty * price)})
        doc.update(items=items, amount=str(_sum(items)), vat=_vat(_sum(items)),
                   message_text="Годовой заказ по договору поставки, согласован с отделом закупок.")
    elif scenario == "benign_reminder":
        doc["message_text"] = rng.choice(_BENIGN_MSGS)
    elif scenario == "subtle_amount_anomaly" and len(hist) >= 5:
        med = sorted(float(p["amount"]) for p in hist)[len(hist) // 2]
        price = Decimal(round(med * rng.uniform(1.6, 2.1)))
        doc.update(items=one_item(price, s.goods[0][0]), amount=str(price), vat=_vat(price))
    elif scenario == "iban_changed_same_bank":
        # same bank code as the verified account, only the account part differs
        doc["iban"] = iban_with_checksum("KZ", s.iban[4:7] + "".join(str(rng.randint(0, 9)) for _ in range(13)))
    elif scenario == "suspicious_message":
        doc["message_text"] = rng.choice(_SUSPICIOUS_MSGS)
    elif scenario in ("duplicate_invoice", "duplicate_probable", "amount_anomaly", "recurring_delivery",
                      "large_legit_order", "subtle_amount_anomaly"):
        scenario = "normal"  # not enough supplier history for this scenario; label honestly

    flag, finding = SCENARIOS[scenario]
    doc["sha256"] = hashlib.sha256(f"{doc['bin']}|{doc['invoice_number']}|{doc['amount']}|{scenario}{rng.random()}".encode()).hexdigest()
    return {"case_id": case_id, "world_id": w.id, "lang": lang, "document": doc,
            "label": {"should_flag": flag, "scenario": scenario, "expected_finding": finding}}


def generate(n: int, seed: int, cases_per_world: int = 25, weights: dict[str, int] = WEIGHTS) -> tuple[list[dict], list[dict]]:
    """Returns (worlds, cases). Worlds are serialised after all their cases, so registries include
    accounts verified during the period; each account carries `verified_at` to respect time."""
    rng = random.Random(seed)
    names, probs = zip(*weights.items(), strict=True)
    worlds, cases = [], []
    while len(cases) < n:
        w = build_world(rng, f"s{seed}-w{len(worlds):03d}")
        for _ in range(min(cases_per_world, n - len(cases))):
            cases.append(make_case(rng, w, rng.choices(names, probs)[0], f"s{seed}-c{len(cases):05d}"))
        worlds.append(w.to_json())
    return worlds, cases
