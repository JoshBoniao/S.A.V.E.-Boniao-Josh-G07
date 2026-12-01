"""Numbers shown on the dashboard (spending by day, month and year, and insights)."""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Count, F, Sum
from django.db.models.functions import TruncMonth, TruncYear
from django.utils import timezone

from tracker.models import Appliance, ElectricityRate, UsageRecord

ZERO = Decimal("0")


def money(value):
    return f"₱{value:,.2f}"


def totals(queryset):
    data = queryset.aggregate(kwh=Sum("kwh"), cost=Sum("cost"))
    return {"kwh": data["kwh"] or ZERO, "cost": data["cost"] or ZERO}


def one_year_earlier(day):
    try:
        return day.replace(year=day.year - 1)
    except ValueError:  # 29 February
        return day.replace(year=day.year - 1, day=28)


def delta(current, previous, label):
    """Compare two amounts. For electricity cost, going up is the 'bad' direction."""
    if not previous:
        text = f"No spending {label}" if not current else f"Nothing to compare {label}"
        return {"direction": "none", "text": text}
    pct = (current - previous) / previous * 100
    if pct > Decimal("0.5"):
        direction, arrow = "up", "▲"
    elif pct < Decimal("-0.5"):
        direction, arrow = "down", "▼"
    else:
        direction, arrow = "flat", "►"
    return {"direction": direction, "pct": pct, "text": f"{arrow} {abs(pct):.0f}% vs {label}"}


def bar_items(points, peak):
    items = []
    for point in points:
        pct = float(point["cost"] / peak * 100) if peak else 0
        point["pct"] = max(pct, 3) if point["cost"] else 0
        items.append(point)
    return items


def daily_series(records, today, days=30):
    start = today - timedelta(days=days - 1)
    rows = (
        records.filter(usage_date__gte=start, usage_date__lte=today)
        .values("usage_date")
        .annotate(cost=Sum("cost"), kwh=Sum("kwh"))
    )
    by_day = {row["usage_date"]: row for row in rows}
    points = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        row = by_day.get(day)
        points.append(
            {
                "label": day.strftime("%b %d, %Y"),
                "short": str(day.day),
                "show_label": day.day % 5 == 0 or offset in (0, days - 1),
                "cost": row["cost"] if row else ZERO,
                "kwh": row["kwh"] if row else ZERO,
                "is_current": day == today,
            }
        )
    peak = max((p["cost"] for p in points), default=ZERO)
    return bar_items(points, peak), peak


def monthly_series(records, today, months=12):
    year, month = today.year, today.month
    starts = []
    for _ in range(months):
        starts.append(date(year, month, 1))
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    starts.reverse()
    rows = (
        records.filter(usage_date__gte=starts[0])
        .annotate(period=TruncMonth("usage_date"))
        .values("period")
        .annotate(cost=Sum("cost"), kwh=Sum("kwh"))
    )
    by_month = {row["period"]: row for row in rows}
    points = []
    for start in starts:
        row = by_month.get(start)
        points.append(
            {
                "label": start.strftime("%B %Y"),
                "short": start.strftime("%b"),
                "show_label": True,
                "cost": row["cost"] if row else ZERO,
                "kwh": row["kwh"] if row else ZERO,
                "is_current": start == today.replace(day=1),
            }
        )
    peak = max((p["cost"] for p in points), default=ZERO)
    return bar_items(points, peak), peak


def breakdown(rows, total_cost):
    result = []
    for row in rows:
        share = (row["cost"] / total_cost * 100) if total_cost else ZERO
        result.append({**row, "share": share})
    return result


def build_dashboard(user):
    today = timezone.localdate()
    is_admin = user.is_household_admin
    appliances = Appliance.objects.all()
    records = UsageRecord.objects.all()
    if not is_admin:
        appliances = appliances.filter(owner=user)
        records = records.filter(user=user)

    month_start = today.replace(day=1)
    year_start = date(today.year, 1, 1)
    yesterday = today - timedelta(days=1)
    last_month_start = (month_start - timedelta(days=1)).replace(day=1)
    last_month_end = last_month_start.replace(
        day=min(today.day, monthrange(last_month_start.year, last_month_start.month)[1])
    )
    last_year_start = date(today.year - 1, 1, 1)
    last_year_end = one_year_earlier(today)

    month_records = records.filter(usage_date__gte=month_start, usage_date__lte=today)
    today_total = totals(records.filter(usage_date=today))
    yesterday_total = totals(records.filter(usage_date=yesterday))
    month_total = totals(month_records)
    last_month_total = totals(
        records.filter(usage_date__gte=last_month_start, usage_date__lte=last_month_end)
    )
    year_total = totals(records.filter(usage_date__gte=year_start, usage_date__lte=today))
    last_year_total = totals(
        records.filter(usage_date__gte=last_year_start, usage_date__lte=last_year_end)
    )

    days_in_month = monthrange(today.year, today.month)[1]
    average_daily = month_total["cost"] / today.day
    projected = average_daily * days_in_month

    daily_bars, daily_peak = daily_series(records, today)
    monthly_bars, monthly_peak = monthly_series(records, today)

    yearly = list(
        records.annotate(period=TruncYear("usage_date"))
        .values("period")
        .annotate(cost=Sum("cost"), kwh=Sum("kwh"), records=Count("id"))
        .order_by("-period")[:5]
    )

    by_category = breakdown(
        month_records.values(name=F("appliance__category__name"))
        .annotate(cost=Sum("cost"), kwh=Sum("kwh"))
        .order_by("-cost"),
        month_total["cost"],
    )
    by_appliance = breakdown(
        month_records.values(
            "appliance_id",
            name=F("appliance__name"),
            sub=F("appliance__category__name"),
            owner=F("user__username"),
        )
        .annotate(cost=Sum("cost"), kwh=Sum("kwh"))
        .order_by("-cost", "name")[:5],
        month_total["cost"],
    )

    busiest = (
        month_records.values("usage_date").annotate(cost=Sum("cost")).order_by("-cost").first()
    )
    days_logged = month_records.values("usage_date").distinct().count()

    scope = "across all households" if is_admin else "in your household"
    insights = []
    if by_appliance:
        top = by_appliance[0]
        insights.append(
            f"{top['name']} is the highest-cost appliance this month "
            f"({top['share']:.0f}% of spending {scope})."
        )
    month_delta = delta(month_total["cost"], last_month_total["cost"], "the same days last month")
    if month_delta["direction"] == "up":
        insights.append(
            f"Spending is {abs(month_delta['pct']):.0f}% higher than the same days last month."
        )
    elif month_delta["direction"] == "down":
        insights.append(
            f"Spending is {abs(month_delta['pct']):.0f}% lower than the same days last month. Nice work."
        )
    if busiest and busiest["cost"]:
        insights.append(
            f"The most expensive day this month was "
            f"{busiest['usage_date'].strftime('%b %d')} ({money(busiest['cost'])})."
        )
    if month_total["cost"]:
        insights.append(
            f"At the current pace, this month will end near {money(projected)} "
            f"({money(average_daily)} per day on average)."
        )

    context = {
        "is_admin": is_admin,
        "today": today,
        "month_label": today.strftime("%B %Y"),
        "year_label": str(today.year),
        "current_rate": ElectricityRate.for_date(today),
        "has_rates": ElectricityRate.objects.exists(),
        "appliance_count": appliances.count(),
        "record_count": records.count(),
        "today_total": today_total,
        "today_delta": delta(today_total["cost"], yesterday_total["cost"], "yesterday"),
        "month_total": month_total,
        "month_delta": month_delta,
        "year_total": year_total,
        "year_delta": delta(year_total["cost"], last_year_total["cost"], "the same period last year"),
        "average_daily": average_daily,
        "projected": projected,
        "days_in_month": days_in_month,
        "days_logged": days_logged,
        "daily_bars": daily_bars,
        "daily_peak": daily_peak,
        "monthly_bars": monthly_bars,
        "monthly_peak": monthly_peak,
        "yearly": yearly,
        "by_category": by_category,
        "by_appliance": by_appliance,
        "insights": insights,
        "recent": records.select_related("appliance", "user")[:5],
        "missing_today": (not is_admin)
        and appliances.exists()
        and not records.filter(usage_date=today).exists(),
    }
    if is_admin:
        User = get_user_model()
        top_users = (
            month_records.values(name=F("user__username"), sub=F("user__household_name"))
            .annotate(cost=Sum("cost"), kwh=Sum("kwh"))
            .order_by("-cost")[:5]
        )
        context.update(
            user_count=User.objects.count(),
            active_users=month_records.values("user").distinct().count(),
            top_users=breakdown(top_users, month_total["cost"]),
        )
    return context