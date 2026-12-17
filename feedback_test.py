
"""Tests add_feedback() against real orders from shopease.db."""

from datetime import datetime

from db import init_db, query, transaction
import tools

TEST_EMAIL = "feedback_test@example.com"

BLOCKED = ("processing", "shipped")

INVALID_IDS = [
    "ORD-00000",
    "ORD-99999",
    "not-an-order",
    ""
]

TEST_ORDER_IDS = []


def check(label, actual, expected):
    assert actual == expected, (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def saved_rows(order_id=None):
    sql = "SELECT * FROM feedback"
    params = []

    if order_id is not None:
        sql += " WHERE order_id = ?"
        params.append(order_id)

    return query(sql, params)


def delete_test_rows():
    if not TEST_ORDER_IDS:
        return

    with transaction() as conn:
        for order_id in TEST_ORDER_IDS:
            conn.execute(
                "DELETE FROM feedback WHERE order_id = ?",
                (order_id,)
            )


def pick_one_order_per_status():
    rows = query("""
        SELECT status, MIN(order_id) AS order_id
        FROM orders
        GROUP BY status
        ORDER BY status
    """)

    return {
        row["status"]: row["order_id"]
        for row in rows
    }


def test_each_status(orders):

    for status, order_id in orders.items():

        feedback_text = f"Feedback for a {status} order"

        result = tools.add_feedback(
            order_id,
            TEST_EMAIL,
            4,
            feedback_text
        )

        print(f"\nTesting status: {status}")
        print("Function response:", result)

        rows = saved_rows(order_id)

        if status in BLOCKED:

            assert isinstance(result, dict), (
                f"{status}: expected dictionary, got {result!r}"
            )

            assert "error" in result, (
                f"{status}: expected rejection, got {result}"
            )

            check(
                f"{status} saved rows",
                len(rows),
                0
            )

            print(f"{status}: rejected, nothing saved")

        else:

            assert isinstance(result, dict), (
                f"{status}: expected dictionary, got {result!r}"
            )

            assert result.get("success") is True, (
                f"{status}: feedback was not reported as successful. "
                f"Actual response: {result}"
            )

            check(
                f"{status} saved rows",
                len(rows),
                1
            )

            row = rows[0]

            check("order_id", row["order_id"], order_id)
            check("rating", row["rating"], 4)
            check("feedback", row["feedback"], feedback_text)

            datetime.fromisoformat(row["created_at"])

            print(f"{status}: accepted, feedback saved")


def test_invalid_orders():

    before = len(query("SELECT * FROM feedback"))

    for bad_id in INVALID_IDS:

        result = tools.add_feedback(
            bad_id,
            TEST_EMAIL,
            5,
            "This order does not exist"
        )

        print(f"Invalid ID {bad_id!r}: {result}")

        assert isinstance(result, dict), (
            f"Expected dictionary, got {result!r}"
        )

        assert "error" in result, (
            f"{bad_id!r}: expected error, got {result}"
        )

        assert "not found" in result["error"].lower(), (
            f"{bad_id!r}: unexpected error {result}"
        )

    after = len(query("SELECT * FROM feedback"))

    check(
        "invalid order IDs saved rows",
        after,
        before
    )

    print("Invalid order IDs: all rejected")


def main():

    init_db()

    orders = pick_one_order_per_status()

    TEST_ORDER_IDS.extend(orders.values())

    try:

        delete_test_rows()

        if not orders:
            raise RuntimeError(
                "No orders found. Run python generate_data.py first."
            )

        for status in BLOCKED:
            assert status in orders, (
                f"No {status} order found. "
                "Run python generate_data.py first."
            )

        test_each_status(orders)

        test_invalid_orders()

        accepted = [
            status for status in orders
            if status not in BLOCKED
        ]

        check(
            "total accepted feedback rows",
            len(query("SELECT * FROM feedback")),
            len(accepted)
        )

        print("\nStatuses tested:", ", ".join(orders))
        print("\nALL CHECKS PASSED")

    finally:
        delete_test_rows()


if __name__ == "__main__":
    main()
