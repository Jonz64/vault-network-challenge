from playwright.sync_api import sync_playwright
import json
import time


def transform_data(items):
    output = []

    for item in items:
        try:
            group = item.get("group", [])
            metrics = item.get("current", {}).get("metrics", {})

            if len(group) < 3:
                continue

            code = group[0]
            date = group[1][:10]  # YYYY-MM-DD
            state = group[2]

            registrations = None
            ftds = None

            # dynamic metric keys
            for key, val in metrics.items():
                if "registrat" in key:
                    registrations = int(val.get("sum", 0))
                elif "ftds" in key:
                    ftds = int(val.get("sum", 0))

            if registrations is None or ftds is None:
                continue

            output.append({
                "date": date,
                "code": code,
                "registrations": registrations,
                "ftds": ftds,
                "state": state
            })

        except Exception:
            continue

    return output


def run():
    collected = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()

        # -----------------------------
        # WebSocket interception
        # -----------------------------
        def handle_ws(ws):
            def on_frame(frame):
                try:
                    data = json.loads(frame)

                    # dataset frames usually contain "group"
                    if isinstance(data, dict):

                        # case 1: single record
                        if "group" in data and "current" in data:
                            collected.append(data)

                        # case 2: batch
                        if "data" in data and isinstance(data["data"], list):
                            for item in data["data"]:
                                collected.append(item)

                except Exception:
                    pass

            ws.on("framereceived", on_frame)

        page.on("websocket", handle_ws)

        # -----------------------------
        # Open dashboard
        # -----------------------------
        page.goto(
            "https://us-east-1.quicksight.aws.amazon.com/sn/account/"
            "vault-network-inteview/dashboards/"
            "3b1cdcb4-3d00-4612-9ff3-4940982b2e99"
        )

        input("Log in, wait for dashboard to fully load, then press Enter...")

        # allow final websocket messages to arrive
        time.sleep(10)

        browser.close()

    # -----------------------------
    # Transform + save output
    # -----------------------------
    output = transform_data(collected)

    # optional dedupe
    unique = {}
    for row in output:
        key = (row["date"], row["code"], row["state"])
        unique[key] = row

    output = list(unique.values())

    with open("output.json", "w") as f:
        json.dump(output, f, indent=2)

    print(f"Saved {len(output)} records to output.json")


if __name__ == "__main__":
    run()