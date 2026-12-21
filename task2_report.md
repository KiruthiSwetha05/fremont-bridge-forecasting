# Task 2: 7-day forecast, 1-7 December 2026

## Method
Only the Total column (with its timestamps) is used, summed to daily crossings. Days with fewer than 23 valid hours are left out.
Models: seasonal naive (same weekday last week), 4-week weekday average, SARIMA (1,0,1)(0,1,1,7) on log counts, and Ridge and gradient boosting with 7 to 28 day lags and calendar features.
Validation: non-overlapping 7-day rolling-origin windows, refitted each time on earlier data only, with no random split. The model with the lowest Nov-Dec MAE is selected.

## 1. Forecast
| Date | Weekday | Ridge + lags | Seasonal naive | 80% interval | Actual |
|---|---|---|---|---|---|
| 1 Dec | Tue | 1,569 | 2,417 | 904-2,454 | n/a |
| 2 Dec | Wed | 1,871 | 1,577 | 1,078-2,927 | n/a |
| 3 Dec | Thu | 1,822 | 765 | 1,049-2,849 | n/a |
| 4 Dec | Fri | 996 | 1,047 | 574-1,559 | n/a |
| 5 Dec | Sat | 776 | 1,987 | 447-1,213 | n/a |
| 6 Dec | Sun | 678 | 1,202 | 391-1,061 | n/a |
| 7 Dec | Mon | 1,061 | 1,777 | 611-1,660 | n/a |

![](charts/t2_forecast.png)

## 2. Model versus baseline
| Model | MAE (bikes/day) | Relative MAE |
|---|---|---|
| Ridge + lags | 494 | 0.72 |
| Gradient boosting + lags | 541 | 0.79 |
| SARIMA | 559 | 0.82 |
| 4-week weekday average | 585 | 0.85 |
| Seasonal naive | 684 | 1.00 |

Ridge + lags cut average error by 28% against seasonal naive on Nov-Dec windows. Across all windows, error reduction against the baseline was 15% on weekdays and 7% on weekends (negative means higher error).
Relative MAE is each model's MAE divided by seasonal naive's on the same 34 windows
(a MASE-style score, not the textbook in-sample MASE).

## 3. Where it can't be trusted
![](charts/t2_errors.png)

Relative error (WAPE) is highest in month 11 at 31%;
December is 26%. The three largest misses:

| Date | Actual | Forecast | Holiday |
|---|---|---|---|
| 19 Jun 2026 | 5,991 | 2,351 | yes |
| 11 Feb 2026 | 5,778 | 2,238 | no |
| 05 Apr 2025 | 4,609 | 1,489 | no |

Weather is not in the data, so it cannot be confirmed or ruled out as a cause.
In the last week of training data, Thu 26 Nov was -80% against its recent weekday median (a US federal holiday). Seasonal naive copies that day straight into the forecast; models using lags can be affected too.

## 4. What the forecast implies
| Days | Forecast avg | Nov 2026 avg | Difference | Early Dec vs Nov, 2023/24/25 |
|---|---|---|---|---|
| Weekdays | 1,464 | 2,332 | -37% | -37%, +12%, +1% |
| Weekends | 727 | 1,433 | -49% | -19%, -7%, -16% |

## 5. Choices and limitations
- **Metric:** MAE, because it reads directly in bicycles per day.
- **Training window:** everything from January 2023, to include as many yearly cycles as possible. Shorter windows were not tested.
- **Missing hours:** 15 left unfilled; days under 23 valid hours are excluded from daily totals, so models learn from slightly fewer days.
- **Limits:** the model was selected on the windows that report its error, and interval coverage was not tested separately.
- **Next steps:** weather data (outside this brief), richer holiday flags, or an hourly model.

## 6. Why does Ridge beat the baseline?
1. Seasonal naive copies one day from last week, so if that day was unusual, the forecast repeats it. Ridge looks at several past weeks as well as calendar details such as weekday, month and holidays.

2. On November–December windows, Ridge's average error was 494 crossings per day, against 684 for the baseline (27.8% lower). A simple 4-week average also beat the baseline (585), which suggests that using more than one week helps. Ridge reduced the error further, to 494.

3. Across all windows, Ridge's advantage was smaller: 618 against 713 (13.3% lower). Gradient boosting (604) and the 4-week average (613) did slightly better than Ridge there. So Ridge is the best choice for November–December in this test, not for every season.

4. Errors are still large (WAPE 29.1% for November–December), so treat the daily numbers as estimates.
