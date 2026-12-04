"""Role E: privacy-conscious provider analytics using aggregate SQL."""
from datetime import date, timedelta

def provider_analytics(conn, provider_id, *, days=30):
    """Metrics for the signed-in provider; workload counts only their recorded actions."""
    days = max(7, min(int(days), 90))
    start = (date.today() - timedelta(days=days - 1)).isoformat()
    totals = {row["status"]: row["count"] for row in conn.execute(
        "SELECT status, COUNT(*) AS count FROM appointments WHERE appointment_date>=? GROUP BY status",
        (start,)).fetchall()}
    total = sum(totals.values())
    outcome_total = totals.get("Completed", 0) + totals.get("No-show", 0)
    no_show_rate = round((totals.get("No-show", 0) / outcome_total) * 100, 1) if outcome_total else 0.0
    trends = [dict(row) for row in conn.execute("""
        SELECT appointment_date AS day, COUNT(*) AS total,
               SUM(CASE WHEN status='Confirmed' THEN 1 ELSE 0 END) AS confirmed,
               SUM(CASE WHEN status='No-show' THEN 1 ELSE 0 END) AS no_show
        FROM appointments WHERE appointment_date>=?
        GROUP BY appointment_date ORDER BY appointment_date
    """, (start,)).fetchall()]
    facility_load = [dict(row) for row in conn.execute("""
        SELECT facility, COUNT(*) AS appointments,
               SUM(CASE WHEN status IN ('Pending','Confirmed','Reschedule requested') THEN 1 ELSE 0 END) AS active
        FROM appointments WHERE appointment_date>=?
        GROUP BY facility ORDER BY appointments DESC, facility LIMIT 10
    """, (start,)).fetchall()]
    actor = f"provider:{provider_id}"
    own = conn.execute("""
        SELECT COUNT(DISTINCT appointment_id) AS touched,
               SUM(CASE WHEN event='status' THEN 1 ELSE 0 END) AS status_updates
        FROM appointment_events WHERE actor=?
    """, (actor,)).fetchone()
    return {
        "period_days": days, "start_date": start, "total_appointments": total,
        "status_counts": totals, "no_show_rate": no_show_rate,
        "outcome_count": outcome_total, "trends": trends,
        "facility_load": facility_load,
        "provider_workload": {"appointments_touched": own["touched"] or 0,
                              "status_updates": own["status_updates"] or 0},
    }
