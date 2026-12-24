"""The choice to electrify a whole mine, and when.

A mine cannot switch one truck at a time. Power supply, chargers, haul roads, crews and maintenance change
together, so the choice here is made once for the site. For every mine and draw:

1. Without a conversion, each truck is renewed at the end of its life with diesel or a hybrid, whichever is
   cheaper. A hybrid needs no site conversion.
2. A conversion in year y buys battery trucks for the whole fleet over a short window. It also pays for
   shared site works, the value left in trucks scrapped early, and revenue lost while the site changes over.
   Trucks due just before y are kept going until then.
3. The gain is the discounted cost of (1) less that of (2), over the years the mine has left. Support
   machines can plug in only once the site has converted, and their saving counts towards the gain.
4. The mine converts in the year that gains most, if there is a gain, and no sooner than its place in the
   supply queue. If it never gains, it stays with (1).
5. Work that moves to a new mine is decided the same way, but a new mine loses no output and scraps nothing.

All money is A$ million in real 2026 dollars, discounted to the first year at the owner's required return."""
from __future__ import annotations

import numba as nb
import numpy as np

PARTS = ["running", "trucks", "early", "chargers", "site_works", "support", "lost_output"]
OPTIONS = ["battery", "swap", "hydrogen"]


@nb.njit(cache=True)
def annuity(rate, years):
    return rate / (1 - (1 + rate) ** -max(years, 1.0))


@nb.njit(cache=True)
def baseline(n, r_d, r_h, a_d, a_h, life, hybrid_from, like_h, rate, spread):
    """For a truck renewed in year c: is it a hybrid? Averages its running cost over its life."""
    pick = np.zeros(n, np.bool_)
    for c in range(n):
        if c < hybrid_from:
            continue
        w = s_d = s_h = 0.0
        for t in range(c, min(n, c + life)):
            d = (1 + rate) ** -(t - c)
            w += d
            s_d += d * r_d[t]
            s_h += d * r_h[t]
        d, h = a_d + s_d / w, a_h[c] + s_h / w
        pick[c] = h < d * (1 + spread * like_h)
    return pick


@nb.njit(cache=True, parallel=True)
def solve(trucks, due, last, earliest, taste, like_h, rate, r_d, r_h, a_d, a_h, hybrid_from, e_run, e_price,
          e_charger, works, day, days, support, forced, plan_share, window, hold_years, hold_cost, resale, spread,
          life, charger_life, support_life, new_works, new_years, wait, deadline, grace,
          new_rule, show):
    """trucks, last, taste, like_h, rate, a_d, works, day: draws x mines. due: draws x mines x years (share of
    the fleet first due). earliest: draws x mines x options, index of the first year allowed. r_d, r_h, a_h:
    draws x mines x long years. e_run, e_charger: draws x mines x options, per truck. e_price: draws x mines x
    options x long years, yearly cost of a battery truck bought then. days: options. support: draws or 1 x
    mines x long years, saving if the site has converted. forced: mines, index of a planned start or -1. new_works:
    share of site works a new mine pays. new_years: years a new mine looks ahead. wait: how far past the last year
    shown a mine may put off converting. Without it, mines that gain by waiting would all convert in the last
    year. deadline: index of the year by which a rule makes every mine convert, or -1. Mines with fewer than
    grace years left after it are let off. new_rule: index from which a new mine must be electric, or a large
    number. show: years kept.

    Returns the start year index (-1 for never), option, gain by part at the best year, the most days of
    lost output it could bear in any year shown, stocks by year, and the year of that most."""
    k, m, n = r_d.shape
    opts = e_run.shape[2]
    start = np.full((k, m), -1, np.int32)
    which = np.zeros((k, m), np.int32)
    parts = np.zeros((k, m, 7))
    best_year = np.zeros((k, m), np.int32)
    bear = np.zeros((k, m))
    bear_year = np.zeros((k, m), np.int32)
    stock = np.zeros((k, m, 5, show))          # diesel, battery, swap, hydrogen, hybrid
    fresh = np.zeros((k, m, show))             # share of a replacement mine that is electric
    fresh_hybrid = np.zeros((k, m, show))
    for i in nb.prange(k):
        for j in range(m):
            r = rate[i, j]
            own = np.int64(i) if len(support) > 1 else np.int64(0)
            end = min(n - 1, int(last[i, j]))
            size = trucks[i, j]
            disc = np.empty(n + 1)
            for t in range(n + 1):
                disc[t] = (1 + r) ** -t
            tail = np.zeros(n + 2)
            for t in range(n - 1, -1, -1):
                tail[t] = tail[t + 1] + (disc[t] if t <= end else 0.0)
            pick = baseline(n, r_d[i, j], r_h[i, j], a_d[i, j], a_h[i, j], life, hybrid_from[i, j],
                            like_h[i, j], r, spread)
            first = np.flatnonzero(due[i, j] > 0)
            # Cost from year t on without a conversion, split into running and trucks, per truck.
            run_left, cap_left = np.zeros((len(first), n + 2)), np.zeros((len(first), n + 2))
            for q in range(len(first)):
                c = first[q]
                for t in range(end, -1, -1):
                    if t < c:
                        a, b = r_d[i, j, t], 0.0
                    else:
                        bought = c + (t - c) // life * life
                        a = r_h[i, j, t] if pick[bought] else r_d[i, j, t]
                        b = a_h[i, j, bought] if pick[bought] else a_d[i, j]
                    run_left[q, t] = run_left[q, t + 1] + disc[t] * a
                    cap_left[q, t] = cap_left[q, t + 1] + disc[t] * b
            scale = 0.0
            for q in range(len(first)):
                scale += due[i, j, first[q]] * (run_left[q, 0] + cap_left[q, 0])
            help_ = np.zeros(n + 2)
            top, top_y, top_o, most, most_y = -1e18, -1, 0, -1e18, -1
            keep = np.zeros(7)
            must = forced[j] < 0 and deadline >= 0 and end >= deadline + grace
            for o in range(opts if forced[j] < 0 else 1):      # a planned start uses fixed charging
                if forced[j] >= 0:
                    y0, y1 = forced[j], forced[j] + 1
                elif must:
                    y0, y1 = max(0, min(earliest[i, j, o], deadline)), deadline + 1
                else:
                    y0, y1 = max(0, earliest[i, j, o]), show + wait
                for y in range(y0, y1):
                    if y > end:
                        break
                    left = end - y + 1
                    p = np.zeros(7)
                    help_[0] = 0.0
                    for t in range(y, end + 1):
                        help_[0] += disc[t] * support[own, j, t] * min(1.0, (t - y + 1) / support_life)
                    p[5] = help_[0]
                    for q in range(len(first)):
                        c, w = first[q], due[i, j, first[q]] * size
                        p[0] += w * (run_left[q, y] - e_run[i, j, o] * tail[y])
                        capital = cap_left[q, y] - e_price[i, j, o, y] * tail[y]
                        if c < y - hold_years:           # renewed since, so part of its cost is lost
                            bought = c + (y - 1 - c) // life * life
                            worth = a_h[i, j, bought] if pick[bought] else a_d[i, j]
                            until = min(end + 1, bought + life)
                            if until > y:
                                p[2] -= w * worth * (1 - resale) * (tail[y] - tail[until])
                        elif c < y:                      # kept going until the change, not renewed
                            capital += cap_left[q, c] - cap_left[q, y] \
                                - hold_cost * a_d[i, j] * (tail[c] - tail[y])
                            p[0] += w * (run_left[q, c] - run_left[q, y])
                            for t in range(c, y):
                                p[0] -= w * disc[t] * r_d[i, j, t]
                        else:                            # scrapped before its time, so bought early
                            early = e_price[i, j, o, y] * (tail[y] - tail[min(c, end + 1)])
                            p[2] -= w * early
                            capital += early
                        p[1] += w * capital
                    p[3] = -size * e_charger[i, j, o] * annuity(r, min(charger_life, left)) * tail[y]
                    p[4] = -works[i, j] * disc[y]
                    before = p.sum()
                    p[6] = -day[i, j] * size * days[o] * disc[y]
                    gain = before + p[6]
                    can = before / disc[y] / max(day[i, j] * size, 1e-9)
                    if y < show and can > most:
                        most, most_y = can, y
                    if gain > top:
                        top, top_y, top_o = gain, y, o
                        keep[:] = p
            bear[i, j] = most if most_y >= 0 else np.nan
            bear_year[i, j] = most_y
            if top_y >= 0:
                parts[i, j] = keep
                best_year[i, j] = top_y
                which[i, j] = top_o
                if forced[j] >= 0 or must or top + spread * taste[i, j] * scale > 0:
                    start[i, j] = top_y
            # Stocks.
            y = start[i, j]
            for t in range(show):
                if t > end:
                    # A new mine takes over the work. It is decided afresh with nothing to lose or scrap.
                    c = end + 1
                    gain_new = -1e18
                    for o in range(opts):
                        if c < earliest[i, j, o]:
                            continue
                        g = 0.0
                        for s in range(c, min(n, c + new_years)):
                            d = (1 + r) ** -(s - c)
                            base = (a_h[i, j, c] + r_h[i, j, s]) if pick[c] else (a_d[i, j] + r_d[i, j, s])
                            g += d * size * (base - e_run[i, j, o] - e_price[i, j, o, c])
                            g += d * support[own, j, s]
                            g -= d * size * e_charger[i, j, o] * annuity(r, charger_life)
                        g -= new_works * works[i, j]            # a new mine needs power supply in any case
                        gain_new = max(gain_new, g)
                    yes = c >= new_rule or (gain_new + spread * taste[i, j] * scale > 0 and gain_new > -1e17)
                    fresh[i, j, t] = 1.0 if yes else 0.0
                    fresh_hybrid[i, j, t] = 1.0 if (pick[c] and not yes) else 0.0
                    continue
                done = 0.0
                if y >= 0 and t >= y:
                    done = min(1.0, (t - y + 1) / window[j])
                    if forced[j] >= 0:
                        done *= plan_share[j]
                hyb = 0.0
                for q in range(len(first)):
                    c = first[q]
                    if t >= c and not (y >= 0 and y - hold_years <= c < y):
                        bought = c + (t - c) // life * life
                        if y >= 0 and bought >= y:
                            bought = bought if done < 1 else -1
                        if bought >= 0 and pick[bought]:
                            hyb += due[i, j, c]
                stock[i, j, 1 + which[i, j], t] += size * done
                stock[i, j, 4, t] = size * hyb * (1 - done)
                stock[i, j, 0, t] = size * (1 - hyb) * (1 - done)
    return start, which, best_year, parts, bear, stock, fresh, fresh_hybrid, bear_year


def queue(available: np.ndarray, full: np.ndarray, u: np.ndarray) -> np.ndarray:
    """First year each mine can start, given its place in the supply queue (u, 0 to 1). Follows the same
    S-curve as the other vehicle groups."""
    u = np.clip(u, 1e-6, 1 - 1e-6)
    return np.maximum(available, available + full * (0.5 + np.log(u / (1 - u)) / 8))
