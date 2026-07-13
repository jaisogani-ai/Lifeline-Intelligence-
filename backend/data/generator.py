"""Deterministic synthetic-data generator for the 5 MSME personas.

The seed (``random.seed(42)``) is set at module import so identical runs produce
identical persona traces. Each persona builds 12 months of bank transactions,
GST filings, invoices, and EPFO records — plus deliberate anomalies for the
fraud and stress personas that downstream agents will detect.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Iterable

from sqlalchemy.orm import Session

from ..models import (
    MSME,
    Transaction,
    GSTFiling,
    Invoice,
    EPFORecord,
)


SEED = 42
MONTHS = 12
TODAY = date(2026, 6, 30)


def _month_start(offset_from_end: int) -> date:
    """Return the first day of the month that is ``offset_from_end`` months back."""
    year = TODAY.year
    month = TODAY.month - offset_from_end
    while month <= 0:
        month += 12
        year -= 1
    return date(year, month, 1)


def _month_end(d: date) -> date:
    next_month = date(d.year + (d.month // 12), (d.month % 12) + 1, 1)
    return next_month - timedelta(days=1)


def _period_label(d: date) -> str:
    return d.strftime("%Y-%m")


def _rand_day_in_month(month_start: date, rng: random.Random) -> date:
    end = _month_end(month_start)
    delta = (end - month_start).days
    return month_start + timedelta(days=rng.randint(0, delta))


@dataclass
class GeneratedMSME:
    """Container for a persona's fully generated dataset."""

    msme: MSME
    transactions: list[Transaction] = field(default_factory=list)
    gst_filings: list[GSTFiling] = field(default_factory=list)
    invoices: list[Invoice] = field(default_factory=list)
    epfo_records: list[EPFORecord] = field(default_factory=list)


class PersonaGenerator:
    """Builds a `GeneratedMSME` for a single persona.

    Sub-classes could exist per persona, but a single class with dispatch keeps
    the code compact — each ``_build_*`` method encodes one persona's shape.
    """

    def __init__(self, seed: int = SEED):
        self.rng = random.Random(seed)

    def build_all(self) -> list[GeneratedMSME]:
        return [
            self._build_rajesh(),
            self._build_meera(),
            self._build_suresh(),
            self._build_anita(),
            self._build_vikram(),
        ]

    # ------------------------------------------------------------------
    # Common helpers
    # ------------------------------------------------------------------

    def _add_txn(
        self,
        bucket: list[Transaction],
        *,
        d: date,
        amount: float,
        direction: str,
        counterparty: str,
        channel: str,
        account: str | None = None,
        is_bounce: int = 0,
    ) -> None:
        bucket.append(
            Transaction(
                date=d,
                amount=round(float(amount), 2),
                direction=direction,
                counterparty=counterparty,
                counterparty_account=account,
                channel=channel,
                is_bounce=is_bounce,
            )
        )

    def _add_gst(
        self,
        bucket: list[GSTFiling],
        *,
        month_start: date,
        turnover: float,
        delay_days: int = 0,
    ) -> None:
        due = date(month_start.year, month_start.month, 20)
        if month_start.month == 12:
            due = date(month_start.year + 1, 1, 20)
        else:
            due = date(month_start.year, month_start.month + 1, 20)
        filed = due + timedelta(days=delay_days)
        bucket.append(
            GSTFiling(
                period=_period_label(month_start),
                turnover_declared=round(float(turnover), 2),
                due_date=due,
                filing_date=filed,
            )
        )

    def _add_epfo(
        self,
        bucket: list[EPFORecord],
        *,
        month_start: date,
        headcount: int,
        wage_per_head: float,
    ) -> None:
        wages = headcount * wage_per_head
        bucket.append(
            EPFORecord(
                period=_period_label(month_start),
                headcount=headcount,
                total_wages=round(wages, 2),
                contribution=round(wages * 0.12, 2),
                filing_date=_month_end(month_start),
            )
        )

    def _add_invoice(
        self,
        bucket: list[Invoice],
        *,
        buyer: str,
        amount: float,
        issue_date: date,
        due_days: int,
        paid_days: int | None,
    ) -> None:
        due = issue_date + timedelta(days=due_days)
        paid = issue_date + timedelta(days=paid_days) if paid_days is not None else None
        bucket.append(
            Invoice(
                buyer=buyer,
                amount=round(float(amount), 2),
                issue_date=issue_date,
                due_date=due,
                paid_date=paid,
            )
        )

    def _monthly_expenses(
        self,
        bucket: list[Transaction],
        month_start: date,
        rent: float,
        wages: float,
        raw_material: float,
    ) -> None:
        self._add_txn(
            bucket,
            d=month_start + timedelta(days=2),
            amount=rent,
            direction="debit",
            counterparty="Landlord",
            channel="NEFT",
        )
        self._add_txn(
            bucket,
            d=_month_end(month_start),
            amount=wages,
            direction="debit",
            counterparty="Payroll (EPFO)",
            channel="NEFT",
        )
        self._add_txn(
            bucket,
            d=month_start + timedelta(days=self.rng.randint(3, 10)),
            amount=raw_material,
            direction="debit",
            counterparty=self.rng.choice(["Kumar Traders", "Bharat Supplies", "Sundar Textiles"]),
            channel="RTGS",
        )

    # ------------------------------------------------------------------
    # Persona: Rajesh — strong manufacturer
    # ------------------------------------------------------------------

    def _build_rajesh(self) -> GeneratedMSME:
        msme = MSME(
            slug="rajesh",
            legal_name="Rajesh Metal Works Pvt Ltd",
            pan_name="RAJESH METAL WORKS PVT LTD",
            gst_name="Rajesh Metal Works Private Limited",
            udyam_name="Rajesh Metal Works Pvt Ltd",
            pan="AAACR1234M",
            gstin="27AAACR1234M1Z5",
            udyam_id="UDYAM-MH-01-0000101",
            sector="Manufacturing — Metals",
            location="Pune, MH",
            opening_balance=18_00_000.0,
            thin_file=0,
            persona_tag="strong_manufacturer",
            borrower_profile="manufacturer",
        )
        txns: list[Transaction] = []
        gst: list[GSTFiling] = []
        inv: list[Invoice] = []
        epfo: list[EPFORecord] = []
        buyers = ["Tata Motors Ltd", "Bharat Forge", "Mahindra Auto", "Force Motors", "Bajaj Auto", "Ashok Leyland"]

        # Rajesh invoices ~₹20L/month across 6 buyers (≈₹2.4Cr/yr). The bulk of
        # sales collect within the month on 20-40d terms → steady inflow, flat
        # trajectory. The receivables book is a small, coherent set of the most
        # recent uncollected invoices (added after the loop).
        for i in range(MONTHS - 1, -1, -1):
            m = _month_start(i)
            base_inflow = self.rng.uniform(19_00_000, 21_00_000)
            per_buyer = base_inflow / len(buyers)
            for buyer in buyers:
                amt = per_buyer * self.rng.uniform(0.9, 1.1)
                issue = m + timedelta(days=self.rng.randint(4, 10))
                dso = self.rng.randint(20, 40)
                self._add_invoice(
                    inv,
                    buyer=buyer,
                    amount=amt,
                    issue_date=issue,
                    due_days=30,
                    paid_days=dso,
                )
                self._add_txn(
                    txns,
                    d=_rand_day_in_month(m, self.rng),
                    amount=amt,
                    direction="credit",
                    counterparty=buyer,
                    channel=self.rng.choice(["NEFT", "RTGS"]),
                )
            self._monthly_expenses(txns, m, rent=1_20_000, wages=7_50_000, raw_material=6_00_000)
            self._add_gst(gst, month_start=m, turnover=base_inflow, delay_days=self.rng.randint(0, 2))
            self._add_epfo(epfo, month_start=m, headcount=8, wage_per_head=45_000)

        # Receivables book: 2 current invoices (issued late June, due late July →
        # outstanding, not overdue) + 1 small overdue slice (issued early May).
        last_month = _month_start(0)
        for buyer in (buyers[0], buyers[1]):
            self._add_invoice(
                inv,
                buyer=buyer,
                amount=self.rng.uniform(2_20_000, 3_00_000),
                issue_date=last_month + timedelta(days=24),
                due_days=30,
                paid_days=None,
            )
        self._add_invoice(
            inv,
            buyer=buyers[2],
            amount=self.rng.uniform(1_40_000, 2_00_000),
            issue_date=_month_start(1) + timedelta(days=5),
            due_days=30,
            paid_days=None,
        )

        return GeneratedMSME(msme=msme, transactions=txns, gst_filings=gst, invoices=inv, epfo_records=epfo)

    # ------------------------------------------------------------------
    # Persona: Meera — liquidity-stressed garment unit
    # ------------------------------------------------------------------

    def _build_meera(self) -> GeneratedMSME:
        msme = MSME(
            slug="meera",
            legal_name="Meera Garments LLP",
            pan_name="MEERA GARMENTS LLP",
            gst_name="Meera Garments LLP",
            udyam_name="Meera Garments LLP",
            pan="AAACM4567N",
            gstin="29AAACM4567N1Z1",
            udyam_id="UDYAM-KA-02-0000202",
            sector="Textiles & Apparel",
            location="Bengaluru, KA",
            opening_balance=6_50_000.0,
            thin_file=0,
            persona_tag="liquidity_stressed",
            borrower_profile="manufacturer",
        )
        txns: list[Transaction] = []
        gst: list[GSTFiling] = []
        inv: list[Invoice] = []
        epfo: list[EPFORecord] = []
        # Reliance dominates — 50% of every month's revenue → concentration warning.
        top_buyer_shares = [("Reliance Retail", 0.50), ("Aditya Birla Fashion", 0.25)]
        small_buyers = ["Local Boutique", "Karnataka Emporium"]

        for i in range(MONTHS - 1, -1, -1):
            m = _month_start(i)
            base_revenue = self.rng.uniform(14_00_000, 16_00_000)

            # Top buyers: only earliest months got paid (i >= 8). Recent 8 months are UNPAID
            # (100+ day-late invoices are the receivables pile).
            for buyer, share in top_buyer_shares:
                amt = base_revenue * share
                delay = self.rng.randint(95, 135)
                paid = i >= 8
                self._add_invoice(
                    inv,
                    buyer=buyer,
                    amount=amt,
                    issue_date=m + timedelta(days=self.rng.randint(3, 8)),
                    due_days=45,
                    paid_days=delay if paid else None,
                )
                if paid:
                    pay_date = m + timedelta(days=delay)
                    self._add_txn(
                        txns,
                        d=pay_date,
                        amount=amt,
                        direction="credit",
                        counterparty=buyer,
                        channel="NEFT",
                    )

            # Small buyers: 12.5% each of revenue, pay on time — but two of them.
            for buyer in small_buyers:
                amt = base_revenue * 0.125
                delay = self.rng.randint(25, 45)
                self._add_txn(
                    txns,
                    d=_rand_day_in_month(m, self.rng),
                    amount=amt,
                    direction="credit",
                    counterparty=buyer,
                    channel=self.rng.choice(["UPI", "NEFT"]),
                )
                self._add_invoice(
                    inv,
                    buyer=buyer,
                    amount=amt,
                    issue_date=m + timedelta(days=self.rng.randint(1, 5)),
                    due_days=30,
                    paid_days=delay,
                )

            # Expenses: real garment unit — wages dominate, expenses scale up
            # slightly in recent months due to raw-material shocks. Sized so
            # historical net is small-positive, giving a ~30-60d runway once the
            # last 8 months of top-buyer receivables stop landing in the account.
            wages = 3_80_000
            raw = 3_20_000 + max(0, (2 - i)) * 40_000
            self._monthly_expenses(txns, m, rent=70_000, wages=wages, raw_material=raw)
            self._add_gst(gst, month_start=m, turnover=base_revenue, delay_days=self.rng.randint(0, 3))
            self._add_epfo(epfo, month_start=m, headcount=6, wage_per_head=32_000)

        return GeneratedMSME(msme=msme, transactions=txns, gst_filings=gst, invoices=inv, epfo_records=epfo)

    # ------------------------------------------------------------------
    # Persona: Suresh — FRAUDULENT trader
    # ------------------------------------------------------------------

    def _build_suresh(self) -> GeneratedMSME:
        msme = MSME(
            slug="suresh",
            legal_name="Suresh Global Traders",
            pan_name="SURESH KUMAR TRADERS",
            gst_name="Suresh Global Trading Co.",
            udyam_name="S Global Traders",
            pan="AACCS8901Q",
            gstin="09AACCS8901Q2Z8",
            udyam_id="UDYAM-UP-04-0000404",
            sector="Trading — Electronics",
            location="Ghaziabad, UP",
            opening_balance=3_00_000.0,
            thin_file=0,
            persona_tag="fraud_ring",
            borrower_profile="trader",
        )
        txns: list[Transaction] = []
        gst: list[GSTFiling] = []
        inv: list[Invoice] = []
        epfo: list[EPFORecord] = []

        ring_accounts = [
            ("Alpha Traders", "ACC-A"),
            ("Bravo Distributors", "ACC-B"),
            ("Charlie Trading", "ACC-C"),
            ("Delta Wholesale", "ACC-D"),
        ]

        total_bank_credits = 0.0
        for i in range(MONTHS - 1, -1, -1):
            m = _month_start(i)
            legit_revenue = self.rng.uniform(3_00_000, 4_50_000)

            for _ in range(self.rng.randint(3, 5)):
                amt = legit_revenue / self.rng.randint(3, 5)
                buyer = self.rng.choice(["Nehru Place Retailer", "Karol Bagh Store", "Chandni Chowk Wholesale"])
                self._add_txn(
                    txns,
                    d=_rand_day_in_month(m, self.rng),
                    amount=amt,
                    direction="credit",
                    counterparty=buyer,
                    channel=self.rng.choice(["UPI", "NEFT"]),
                )
                self._add_invoice(
                    inv,
                    buyer=buyer,
                    amount=amt,
                    issue_date=m + timedelta(days=self.rng.randint(1, 5)),
                    due_days=15,
                    paid_days=self.rng.randint(10, 25),
                )

            for cycle_start_day in (5, 15, 25):
                cycle_day = m + timedelta(days=cycle_start_day)
                cycle_amount = self.rng.choice([4_00_000, 4_50_000, 5_00_000])
                for j, (name, acc) in enumerate(ring_accounts):
                    next_name, _ = ring_accounts[(j + 1) % len(ring_accounts)]
                    txn_day = cycle_day + timedelta(days=j)
                    if txn_day > _month_end(m):
                        continue
                    self._add_txn(
                        txns,
                        d=txn_day,
                        amount=cycle_amount,
                        direction="credit",
                        counterparty=name,
                        channel="UPI",
                        account=acc,
                    )
                    self._add_txn(
                        txns,
                        d=txn_day,
                        amount=cycle_amount,
                        direction="debit",
                        counterparty=next_name,
                        channel="UPI",
                        account=acc,
                    )

            if i <= 1:
                for _ in range(6):
                    burst_amt = self.rng.uniform(10_00_000, 15_00_000)
                    burst_day = _rand_day_in_month(m, self.rng)
                    self._add_txn(
                        txns,
                        d=burst_day,
                        amount=burst_amt,
                        direction="credit",
                        counterparty=self.rng.choice([n for n, _ in ring_accounts]),
                        channel="UPI",
                    )

            self._monthly_expenses(txns, m, rent=40_000, wages=1_20_000, raw_material=1_80_000)
            month_credits = sum(t.amount for t in txns if t.direction == "credit" and t.date >= m and t.date <= _month_end(m))
            total_bank_credits += month_credits
            declared = month_credits * 0.65
            self._add_gst(gst, month_start=m, turnover=declared, delay_days=self.rng.randint(3, 12))
            self._add_epfo(epfo, month_start=m, headcount=2, wage_per_head=18_000)

        return GeneratedMSME(msme=msme, transactions=txns, gst_filings=gst, invoices=inv, epfo_records=epfo)

    # ------------------------------------------------------------------
    # Persona: Anita — thin-file NTC kirana
    # ------------------------------------------------------------------

    def _build_anita(self) -> GeneratedMSME:
        msme = MSME(
            slug="anita",
            legal_name="Anita General Store",
            pan_name="ANITA GENERAL STORE",
            gst_name="Anita General Store",
            udyam_name="Anita General Store",
            pan="ABCPA6789R",
            gstin=None,
            udyam_id="UDYAM-BR-05-0000505",
            sector="Kirana — Retail",
            location="Patna, BR",
            opening_balance=45_000.0,
            thin_file=1,
            persona_tag="ntc_kirana",
            borrower_profile="kirana",
        )
        txns: list[Transaction] = []
        gst: list[GSTFiling] = []
        inv: list[Invoice] = []
        epfo: list[EPFORecord] = []

        for i in range(MONTHS - 1, -1, -1):
            m = _month_start(i)
            monthly_inflow = self.rng.uniform(80_000, 1_20_000)
            for _ in range(self.rng.randint(25, 40)):
                per_txn = monthly_inflow / self.rng.randint(25, 40)
                self._add_txn(
                    txns,
                    d=_rand_day_in_month(m, self.rng),
                    amount=per_txn,
                    direction="credit",
                    counterparty=self.rng.choice(["UPI Customer", "PhonePe Customer", "Paytm Customer"]),
                    channel="UPI",
                )
            self._add_txn(
                txns,
                d=m + timedelta(days=3),
                amount=15_000,
                direction="debit",
                counterparty="Landlord",
                channel="UPI",
            )
            self._add_txn(
                txns,
                d=m + timedelta(days=self.rng.randint(4, 10)),
                amount=self.rng.uniform(35_000, 55_000),
                direction="debit",
                counterparty="Distributor — FMCG",
                channel="UPI",
            )
            self._add_epfo(epfo, month_start=m, headcount=3, wage_per_head=14_000)

        return GeneratedMSME(msme=msme, transactions=txns, gst_filings=gst, invoices=inv, epfo_records=epfo)

    # ------------------------------------------------------------------
    # Persona: Vikram — deteriorating electronics
    # ------------------------------------------------------------------

    def _build_vikram(self) -> GeneratedMSME:
        msme = MSME(
            slug="vikram",
            legal_name="Vikram Electronics",
            pan_name="VIKRAM ELECTRONICS",
            gst_name="Vikram Electronics",
            udyam_name="Vikram Electronics",
            pan="AAECV2345K",
            gstin="07AAECV2345K1Z9",
            udyam_id="UDYAM-DL-06-0000606",
            sector="Electronics — Retail & Repair",
            location="New Delhi, DL",
            opening_balance=4_20_000.0,
            thin_file=0,
            persona_tag="deteriorating",
            borrower_profile="services",
        )
        txns: list[Transaction] = []
        gst: list[GSTFiling] = []
        inv: list[Invoice] = []
        epfo: list[EPFORecord] = []
        buyers = ["Nehru Place Retailer", "Karol Bagh Store", "Lajpat Nagar Retail", "Rohini Distributors"]

        for i in range(MONTHS - 1, -1, -1):
            m = _month_start(i)
            months_back = i
            trend_factor = 1.0 - (0.02 * (MONTHS - 1 - months_back))
            base_inflow = self.rng.uniform(10_00_000, 12_00_000) * max(trend_factor, 0.55)
            for _ in range(self.rng.randint(4, 6)):
                buyer = self.rng.choice(buyers)
                amt = base_inflow / self.rng.randint(4, 6)
                self._add_txn(
                    txns,
                    d=_rand_day_in_month(m, self.rng),
                    amount=amt,
                    direction="credit",
                    counterparty=buyer,
                    channel=self.rng.choice(["NEFT", "UPI"]),
                )
                delay = self.rng.randint(25, 55)
                self._add_invoice(
                    inv,
                    buyer=buyer,
                    amount=amt,
                    issue_date=m + timedelta(days=self.rng.randint(1, 5)),
                    due_days=30,
                    paid_days=delay,
                )

            bounces_this_month = max(0, (MONTHS - 1 - months_back) - 6)
            for _ in range(bounces_this_month):
                self._add_txn(
                    txns,
                    d=_rand_day_in_month(m, self.rng),
                    amount=self.rng.uniform(50_000, 1_50_000),
                    direction="debit",
                    counterparty="Cheque Bounce — Supplier",
                    channel="Cheque",
                    is_bounce=1,
                )

            self._monthly_expenses(txns, m, rent=1_00_000, wages=4_20_000, raw_material=5_00_000)
            filing_delay = max(0, (MONTHS - 1 - months_back) - 8) * 4
            self._add_gst(gst, month_start=m, turnover=base_inflow, delay_days=filing_delay + self.rng.randint(0, 2))
            self._add_epfo(epfo, month_start=m, headcount=5, wage_per_head=28_000)

        return GeneratedMSME(msme=msme, transactions=txns, gst_filings=gst, invoices=inv, epfo_records=epfo)


def persist(db: Session, generated: Iterable[GeneratedMSME]) -> None:
    """Write generated personas into the SQLite DB."""
    for g in generated:
        db.add(g.msme)
        db.flush()
        for t in g.transactions:
            t.msme_id = g.msme.id
        for f in g.gst_filings:
            f.msme_id = g.msme.id
        for inv in g.invoices:
            inv.msme_id = g.msme.id
        for e in g.epfo_records:
            e.msme_id = g.msme.id
        db.add_all(g.transactions)
        db.add_all(g.gst_filings)
        db.add_all(g.invoices)
        db.add_all(g.epfo_records)
    db.commit()
