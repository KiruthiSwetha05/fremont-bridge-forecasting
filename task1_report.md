# Task 1: Fremont Bridge data insights (2023-01-01 to 2026-11-30)

## Missing values: treatment and reason
There are 15 missing hours in Total.
- 4 are the 2:00 hour on spring daylight-saving Sundays. That clock hour does not exist, so nothing was filled.
- Other gaps: 18 Apr 2023 (11 h). The data does not show the cause.

Missing hours were left blank, not set to zero or interpolated: zero would claim nobody crossed, and filled values would be invented.
Days with fewer than 23 valid hours are excluded from daily totals (18 Apr 2023), because a partial sum looks falsely low. Hourly averages use the hours that exist.


## 1. Commuting and leisure look different
Weekdays peak at 8:00 (369 per hour) and 17:00 (420).
Weekends peak at 14:00 (189).
![](charts/1_commute.png)

## 2. The busier sidewalk depends on the time of day
On weekdays the West sidewalk carries 63% of crossings at 8:00 and 55% at 17:00.
This is consistent with a direction-of-travel effect, though the data does not record direction.
![](charts/2_sidewalk.png)

## 3. Season matters
June-August averages 3918 crossings a day and December-February 1678 (2.3 times).
![](charts/3_season.png)

## 4. Year-over-year change
Comparing January-November only, the daily average changed +36.7% from 2023 to 2026.
![](charts/4_years.png)

## 5. Holidays and anomalies
Weekday US federal holidays run at a median 65% of a typical same weekday.
The most unusual day was 01 Mar 2025: 2315 against 778 expected. The cause is not identified by this data.
![](charts/5_anomalies.png)

_Method note: "expected" uses weeks before and after each day. It describes anomalies only and is not used by any forecasting model._
