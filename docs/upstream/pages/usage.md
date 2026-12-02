> ## Documentation Index
> Fetch the complete documentation index at: https://docs.x.com/llms.txt
> Use this file to discover all available pages before exploring further.

# Usage

> The Usage endpoints let you monitor your API usage and, for Pay-per-use (PPU) accounts, check your credit balance. Reference for the X API v2 standard tier covering usage.

The Usage endpoint lets you monitor your API usage, including the number of Posts consumed. Track your usage programmatically to manage costs and stay within limits.

> [!NOTE]
>
> Pay-per-usage plans are subject to a monthly cap of 3 million Post reads. If you need higher volume, consider an [Enterprise plan](https://docs.x.com/forms/enterprise-api-interest.md).

## Overview

> [card] Post usage
>
> Track Posts consumed

> [card] Daily breakdown
>
> View usage by day

> [card] App-level
>
> Monitor usage across your App

***

## Endpoints

| Method | Endpoint | Description |
| :- | :- | :- |
| GET | [`/2/usage/tweets`](https://docs.x.com/x-api/usage/get-usage) | Get Post usage data |
| GET | [`/2/usage/credits`](https://docs.x.com/x-api/usage/get-usage-credits) | Get your Pay-per-use (PPU) credit balance in USD |

***

## Response data

By default, `GET /2/usage/tweets` returns your Project's current billing-cycle Post usage (`project_usage`), monthly cap (`project_cap`), cap reset day (`cap_reset_day`), and `project_id`. Pass `usage.fields=daily_project_usage,daily_client_app_usage` (and optional `days`, from `1` to `90`, default `7`) to include daily breakdowns:

```json title="Example response" lines wrap icon="https://mintcdn.com/x-preview/Vn2KEkZaPF9LiPi3/icons/xds/icon-brackets.svg?fit=max&auto=format&n=Vn2KEkZaPF9LiPi3&q=85&s=ed2428e77bab43e57800e1a590e982fa" theme={null}
{
  "data": {
    "cap_reset_day": 10,
    "project_cap": "10000000",
    "project_id": "1234567890",
    "project_usage": "30840",
    "daily_project_usage": {
      "project_id": "1234567890",
      "usage": [
        {
          "date": "2026-01-14T00:00:00.000Z",
          "usage": "15420"
        },
        {
          "date": "2026-01-15T00:00:00.000Z",
          "usage": "15420"
        }
      ]
    },
    "daily_client_app_usage": [
      {
        "client_app_id": "12345678",
        "usage_result_count": 2,
        "usage": [
          {
            "date": "2026-01-14T00:00:00.000Z",
            "usage": "15420"
          },
          {
            "date": "2026-01-15T00:00:00.000Z",
            "usage": "15420"
          }
        ]
      }
    ]
  }
}
```

### Fields

| Field | Description |
| :- | :- |
| `project_id` | Your Project's ID |
| `project_usage` | Total deduplicated Posts consumed by the Project in the current billing cycle |
| `project_cap` | Your Project's monthly Post cap |
| `cap_reset_day` | Day of the month when your monthly Post cap resets |
| `daily_project_usage` | Daily UTC deduplicated Post usage for the Project (`project_id` and `usage` array of `{ date, usage }`). Requires `usage.fields=daily_project_usage`. |
| `daily_client_app_usage` | Daily UTC deduplicated Post usage per App (`client_app_id`, `usage_result_count`, and `usage` array of `{ date, usage }`). Requires `usage.fields=daily_client_app_usage`. |
| `date` | UTC day of the usage entry in ISO 8601 format (`YYYY-MM-DDT00:00:00.000Z`) |
| `usage` | Number of deduplicated Posts consumed on that UTC day (string) |

***

## Example request

```bash theme={null}
curl "https://api.x.com/2/usage/tweets?days=7&usage.fields=daily_project_usage,daily_client_app_usage" \
  -H "Authorization: Bearer $BEARER_TOKEN"
```

***

## Use cases

* **Cost monitoring** — Track consumption against your budget
* **Alerting** — Set up alerts when approaching limits
* **Optimization** — Identify high-consumption endpoints
* **Reporting** — Generate usage reports

> [!TIP]
>
> Resources are deduplicated within a 24-hour UTC window, so requesting the same resource multiple times in a day only counts as one charge. [Learn more about pricing →](https://docs.x.com/x-api/getting-started/pricing.md)

***

## Getting started

> [!NOTE]
>
> **Prerequisites**
>
> * An approved [developer account](https://developer.x.com/en/portal/petition/essential/basic-info)
> * A [Project and App](https://docs.x.com/resources/fundamentals/developer-apps.md) in the Developer Console
> * Your App's [Bearer Token](https://docs.x.com/resources/fundamentals/authentication)

> [card] [API Reference](https://docs.x.com/x-api/usage/get-usage.md)
>
> Full endpoint documentation

> [card] [Developer Console](https://developer.x.com/en/portal/dashboard)
>
> View usage in the dashboard
