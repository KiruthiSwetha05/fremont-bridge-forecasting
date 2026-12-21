**Why does Ridge beat the baseline?**
1. Seasonal naive copies one day from last week, so if that day was unusual, the forecast repeats it. Ridge looks at several past weeks as well as calendar details such as weekday, month and holidays.

2. On November–December windows, Ridge's average error was 494 crossings per day, against 684 for the baseline (27.8% lower). A simple 4-week average also beat the baseline (585), which suggests that using more than one week helps. Ridge reduced the error further, to 494.

3. Across all windows, Ridge's advantage was smaller: 618 against 713 (13.3% lower). Gradient boosting (604) and the 4-week average (613) did slightly better than Ridge there. So Ridge is the best choice for November–December in this test, not for every season.

4. Errors are still large (WAPE 29.1% for November–December), so treat the daily numbers as estimates.