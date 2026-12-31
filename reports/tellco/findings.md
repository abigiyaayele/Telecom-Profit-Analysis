# Findings

148,932 sessions from 106,853 customers, 04 April 2019 to 30 April 2019. Rows left out: 1 no start or end time, 1,065 no phone number, 3 not a personal mobile number.

## Can the data be trusted?

| check | result | finding | what the analysis does |
| --- | --- | --- | --- |
| Empty rows | Problem | 1 with no start or end time | Dropped |
| Duration unit | Problem | "Dur. (ms)" is in seconds; "Dur. (ms).1" is in milliseconds | Duration is calculated from the start and end times |
| Period covered | Problem | Sessions start from 04 April to 29 April 2019, but all of them end between 24 April and 30 April 2019 | Earlier sessions are missing unless they were very long, so growth is not measured |
| Traffic totals | Problem | Download total equals the sum of all apps in 0.0% of sessions, and the sum without "Other" in 100.0%; Upload total equals the sum of all apps in 100.0% of sessions, and the sum without "Other" in 0.0% | Totals are recalculated |
| Customer numbers | Problem | 1,066 sessions have no phone number and 3 have one that is not a personal mobile number | Dropped, because they cannot be linked to a person's behaviour |
| Missing network measurements | Problem | Delay is missing in 18.6% of sessions and resent data in 58.8% | Left empty instead of filled with the average, which outliers distort |
| Counter limit | Problem | Largest resent volume is 4,294,425,570 bytes; a 32-bit counter stops at 4,294,967,296 | Ranks and medians are used, which very large values do not affect |
| App volumes | Problem | 14 of 14 app columns are spread evenly from zero to their maximum, as random numbers are and real usage is not | App volumes are described but not used to score or group customers |

![App volumes](figures/app_spread.png)

## Which devices do customers use?

Routers include hotspots and modems. The maker and model tables cover phones only.

| device | customers | share | sessions | hours | delay (ms) | speed (kbps) |
| --- | --- | --- | --- | --- | --- | --- |
| phone | 87,689 | 82.1% | 1.3 | 28.7 | 41 | 62 |
| router | 12,495 | 11.7% | 1.8 | 24.0 | 72 | 32,369 |
| unknown | 6,669 | 6.2% | 1.3 | 36.1 | 41 | 52 |

| maker | customers | share |
| --- | --- | --- |
| Apple | 42,592 | 48.6% |
| Samsung | 30,780 | 35.1% |
| Huawei | 9,318 | 10.6% |
| Sony Mobile Communications Ab | 949 | 1.1% |
| Wiko Global Sasu | 715 | 0.8% |
| Xiaomi Communications Co Ltd | 374 | 0.4% |
| Oneplus Technology (Shenzhen) Co Ltd | 297 | 0.3% |
| Asustek | 285 | 0.3% |
| Tcl Communication Ltd | 255 | 0.3% |
| Lenovo | 225 | 0.3% |

![Phone makers](figures/makers.png)

| maker | handset | customers | share |
| --- | --- | --- | --- |
| Apple | Apple iPhone 6S (A1688) | 6,759 | 15.9% |
| Apple | Apple iPhone 6 (A1586) | 6,260 | 14.7% |
| Apple | Apple iPhone 7 (A1778) | 4,699 | 11.0% |
| Apple | Apple iPhone Se (A1723) | 3,754 | 8.8% |
| Apple | Apple iPhone 8 (A1905) | 3,543 | 8.3% |
| Samsung | Samsung Galaxy S8 (Sm-G950F) | 3,245 | 10.5% |
| Samsung | Samsung Galaxy J5 (Sm-J530) | 2,748 | 8.9% |
| Samsung | Samsung Galaxy A5 Sm-A520F | 2,708 | 8.8% |
| Samsung | Samsung Galaxy J3 (Sm-J330) | 2,589 | 8.4% |
| Samsung | Samsung Galaxy S7 (Sm-G930X) | 2,292 | 7.4% |
| Huawei | Huawei P20 Lite Huawei Nova 3E | 1,531 | 16.4% |
| Huawei | Huawei P20 | 1,109 | 11.9% |
| Huawei | Huawei Y6 2018 | 757 | 8.1% |
| Huawei | Huawei P20 Pro | 730 | 7.8% |
| Huawei | Huawei Fig-Lx1 | 669 | 7.2% |

## Which apps carry the traffic?

These volumes are described for completeness only. They look randomly generated, so they do not show which apps customers prefer.

| app | share | gigabytes |
| --- | --- | --- |
| gaming | 46.9% | 64,088.2 |
| other | 46.8% | 63,953.2 |
| youtube | 2.5% | 3,372.1 |
| netflix | 2.5% | 3,370.0 |
| google | 0.9% | 1,162.8 |
| email | 0.2% | 336.5 |
| social_media | 0.2% | 272.3 |

## How engaged are customers?

Customers fall into 4 groups.

| group | customers | share | median sessions | median hours |
| --- | --- | --- | --- | --- |
| 1 | 22,012 | 20.6% | 1 | 8.3 |
| 2 | 56,840 | 53.2% | 1 | 29.5 |
| 3 | 20,746 | 19.4% | 2 | 48.0 |
| 4 | 7,255 | 6.8% | 3 | 98.9 |

## Who should the network team look at first?

Customers are split at the median activity and the median delay for their kind of device, so the four groups are relative. Activity combines sessions and time connected.

| segment | customers | share | sessions | hours | delay (ms) | routers |
| --- | --- | --- | --- | --- | --- | --- |
| Keep: active, shorter delay | 23,580 | 26.7% | 1.8 | 48.0 | 32 | 10.3% |
| Fix first: active, longer delay | 18,658 | 21.1% | 2.0 | 48.0 | 61 | 14.9% |
| Grow: less active, shorter delay | 21,248 | 24.1% | 1.0 | 24.0 | 33 | 17.5% |
| Watch: less active, longer delay | 24,828 | 28.1% | 1.0 | 15.2 | 80 | 13.4% |

![Segments](figures/segments.png)

## Does the network differ between phones?

Among the most common phones, the model explains 1.6% of the variation in delay rankings.

![Handset delay](figures/handset_delay.png)

## Do customers with a better network come back?

33,816 customers had finished a session by 26 April 2019, and 14.5% of them started another one later. Adding network quality makes no practical difference to the overall prediction. Once past usage and the kind of device are known, it changes the AUC by +0.001 (95% range +0.000 to +0.002).

| device | customers | came back |
| --- | --- | --- |
| Phones and unknown devices | 27,288 | 9.3% |
| Routers | 6,528 | 36.4% |

| model | AUC | average precision | Brier score |
| --- | --- | --- | --- |
| Average return rate | 0.500 | 0.145 | 0.1240 |
| Logistic, usage only | 0.700 | 0.221 | 0.1178 |
| Logistic, usage and device | 0.766 | 0.342 | 0.1087 |
| Logistic, usage, device and network | 0.767 | 0.341 | 0.1087 |
| Boosted trees, everything | 0.769 | 0.347 | 0.1081 |

**The worst-served phone customers came back less often.** Against customers with similar time connected, days since the last session and number of sessions, the slowest fifth had 0.58 times the odds of returning (95% range 0.50 to 0.64). This comparison is exploratory, so confirm it on another period before acting on it.

| phones by delay, fifth | customers | shortest delay (ms) | longest delay (ms) | came back |
| --- | --- | --- | --- | --- |
| 1 | 4,717 | 9 | 32 | 10.1% |
| 2 | 4,717 | 32 | 41 | 10.0% |
| 3 | 4,716 | 41 | 53 | 9.4% |
| 4 | 4,717 | 53 | 97 | 9.5% |
| 5 | 4,717 | 97 | 64,640 | 4.4% |

This is an association. It does not prove that the network causes customers to stay or leave, and a few days are too short to call it churn.

![Repeat use models](figures/repeat_use.png)

## Is TellCo worth buying?

This data cannot answer that. It has no revenue, prices or costs. Use `tellco break-even` to see what each customer would have to earn at a given price.
