import "../helpers/BuybackInvariants.spec";
import "../helpers/Rounding.spec";

/*
 * TokenBuyback._enforceCapAndDetectSlippage: the exact usage after a buyback, when the check reverts, the decay of the
 * usage, and how much one buyback can add.
 *
 * The check runs for real, on its own, through TokenBuybackHarness. That `executeBuyback` calls it once with the real
 * amounts is in BuybackCapInput.spec. The oracle gives any price or reverts, and unrelated prices before and after a
 * refresh (OracleSummary.spec). Quotients are stated with products (Rounding.spec), except in
 * `oneBuybackIsBounded`.
 *
 * The bound for one buyback: usdIn <= after - before + cap * elapsed / WINDOW + 1. The first buyback of a period adds at
 * most the usage it leaves, and every later one adds a step (`boundAddsUp`). While the cap stays the same, n + 1 buybacks
 * within T seconds from the first to the last spend at most cap * (1 + T / WINDOW) + n. So one full window allows up to
 * two times the cap, not one (`oneDayCanPassTheCapSatisfy`).
 *
 * Limits: no loops, `loop_iter` 3.
 */

/// Value in USD, rounded down. The quotient always exists and is unique, so this restricts nothing
function usdValue(uint256 amount, uint256 price) returns mathint {
    mathint value;
    require isFloor(value, amount * price, ONE());
    return value;
}

/// What is left of the usage `elapsed` seconds later, rounded down
function decayedUsage(uint256 used, mathint elapsed) returns mathint {
    if (elapsed >= WINDOW()) {
        return 0;
    }
    mathint left;
    // The quotient always exists and is unique, so this restricts nothing
    require isFloor(left, used * (WINDOW() - elapsed), WINDOW());
    return left;
}

/// Neither price was refreshed yet, so code that skips a refresh reads an unrelated old price
function bothPricesOld(address tokenIn) returns bool {
    address oracle = RESILIENT_ORACLE();
    return !priceRefreshedG[oracle][tokenIn] && !priceRefreshedG[oracle][BASE_ASSET()];
}

// ---------------------------------------------------------------- usage and reverts

/// The new usage is the decayed old one plus the value of the input at the refreshed price, and never above the cap.
/// The cap and the threshold stay (TokenBuyback.sol:384 to :401)
rule capCheckRecordsUsage(env e, address tokenIn, uint256 amountIn, uint256 amountOut) {
    require bothPricesOld(tokenIn); // Scenario: start of a transaction
    uint256 cap0 = dailyCapUsd();
    uint256 threshold0 = slippageEventUsd();
    mathint decayed = decayedUsage(usdConsumedInWindow(), e.block.timestamp - lastUpdate());
    mathint usdIn = usdValue(amountIn, newPriceG[RESILIENT_ORACLE()][tokenIn]);
    enforceCapAndDetectSlippage(e, tokenIn, amountIn, amountOut);
    assert usdConsumedInWindow() == decayed + usdIn;
    assert decayed + usdIn <= cap0;
    assert usdIn <= usdConsumedInWindow(); // Where the bound over a period starts
    assert lastUpdate() == e.block.timestamp;
    assert dailyCapUsd() == cap0 && slippageEventUsd() == threshold0;
}

/// Half a window later, with usage left from before and an old price that differs
rule capCheckRecordsUsageSatisfy(env e, address tokenIn, uint256 amountIn, uint256 amountOut) {
    require bothPricesOld(tokenIn); // Scenario: start of a transaction
    address oracle = RESILIENT_ORACLE();
    uint256 used0 = usdConsumedInWindow();
    mathint elapsed = e.block.timestamp - lastUpdate();
    enforceCapAndDetectSlippage(e, tokenIn, amountIn, amountOut);
    satisfy elapsed == 43200 && used0 == 10^18 && amountIn == 3 && newPriceG[oracle][tokenIn] == 10^36
        && oldPriceG[oracle][tokenIn] == 10^18 && usdConsumedInWindow() > used0;
}

/// The check goes through exactly when both prices work, nothing overflows, and the decayed usage plus the input fits
/// in the cap. A loss in the swap is no reason to revert (TokenBuyback.sol:384 to :408)
rule capCheckRunsExactlyWhen(env e, address tokenIn, uint256 amountIn, uint256 amountOut) {
    require bothPricesOld(tokenIn); // Scenario: start of a transaction
    address oracle = RESILIENT_ORACLE();
    address base = BASE_ASSET();
    uint256 cap = dailyCapUsd();
    uint256 used = usdConsumedInWindow();
    uint256 priceIn = newPriceG[oracle][tokenIn];
    uint256 priceBase = newPriceG[oracle][base];
    mathint elapsed = e.block.timestamp - lastUpdate();
    mathint decayed = decayedUsage(used, elapsed);
    mathint usdIn = usdValue(amountIn, priceIn);
    bool pricesWork = !priceFailsG[oracle][tokenIn] && !priceFailsG[oracle][base] && priceIn != 0 && priceBase != 0;
    bool fits = amountIn * priceIn <= max_uint256 && amountOut * priceBase <= max_uint256
        && (elapsed >= WINDOW() || used * (WINDOW() - elapsed) <= max_uint256);
    enforceCapAndDetectSlippage@withrevert(e, tokenIn, amountIn, amountOut);
    bool ran = !lastReverted;
    assert ran <=> e.msg.value == 0 && pricesWork && elapsed >= 0 && fits && decayed + usdIn <= cap;
}

/// A check that fails only because of the cap, with usage the decay has not cleared
rule capCheckRunsExactlyWhenSatisfy(env e, address tokenIn, uint256 amountIn, uint256 amountOut) {
    require bothPricesOld(tokenIn); // Scenario: start of a transaction
    address oracle = RESILIENT_ORACLE();
    address base = BASE_ASSET();
    uint256 cap = dailyCapUsd();
    uint256 used = usdConsumedInWindow();
    mathint elapsed = e.block.timestamp - lastUpdate();
    enforceCapAndDetectSlippage@withrevert(e, tokenIn, amountIn, amountOut);
    satisfy lastReverted && e.msg.value == 0 && elapsed == 43200 && used == 8 * 10^18 && cap == 10 * 10^18
        && amountIn == 7 * 10^18 && newPriceG[oracle][tokenIn] == 10^18 && newPriceG[oracle][base] == 10^18
        && !priceFailsG[oracle][tokenIn] && !priceFailsG[oracle][base] && amountOut == amountIn;
}

// ---------------------------------------------------------------- decay

/// With nothing spent, the usage falls in a straight line and is rounded down (TokenBuyback.sol:393)
rule decayIsExact(env e, address tokenIn) {
    uint256 used0 = usdConsumedInWindow();
    mathint elapsed = e.block.timestamp - lastUpdate();
    enforceCapAndDetectSlippage(e, tokenIn, 0, 0);
    assert elapsed < WINDOW() => isFloor(usdConsumedInWindow(), used0 * (WINDOW() - elapsed), WINDOW());
    assert elapsed >= WINDOW() => usdConsumedInWindow() == 0;
}

/// A quarter of a window takes a quarter of the usage
rule decayIsExactSatisfy(env e, address tokenIn) {
    uint256 used0 = usdConsumedInWindow();
    mathint elapsed = e.block.timestamp - lastUpdate();
    enforceCapAndDetectSlippage(e, tokenIn, 0, 0);
    satisfy elapsed == 21600 && used0 == 4 * 10^18 && usdConsumedInWindow() == 3 * 10^18;
}

/// After a full window the old usage counts for nothing (TokenBuyback.sol:393)
rule fullWindowClearsUsage(env e, address tokenIn, uint256 amountIn, uint256 amountOut) {
    require bothPricesOld(tokenIn); // Scenario: start of a transaction
    require e.block.timestamp - lastUpdate() >= WINDOW(); // Scenario: a full window later
    uint256 price = newPriceG[RESILIENT_ORACLE()][tokenIn];
    enforceCapAndDetectSlippage(e, tokenIn, amountIn, amountOut);
    assert isFloor(usdConsumedInWindow(), amountIn * price, ONE());
}

/// Exactly one window later
rule fullWindowClearsUsageSatisfy(env e, address tokenIn, uint256 amountIn, uint256 amountOut) {
    require bothPricesOld(tokenIn); // Scenario: start of a transaction
    uint256 used0 = usdConsumedInWindow();
    mathint elapsed = e.block.timestamp - lastUpdate();
    enforceCapAndDetectSlippage(e, tokenIn, amountIn, amountOut);
    satisfy elapsed == WINDOW() && used0 == 5 * 10^18 && usdConsumedInWindow() == 2 * 10^18;
}

// ---------------------------------------------------------------- bound for one buyback

/// Arithmetic: within a window the decay takes at most cap * elapsed / WINDOW + 1 from a usage within the cap
rule decayIsBounded(mathint used, mathint cap, mathint elapsed, mathint decayed) {
    require used >= 0 && used <= cap; // Checked as `usageWithinCap`
    require elapsed >= 0 && elapsed < WINDOW(); // Scenario: less than a window later
    require isFloor(decayed, used * (WINDOW() - elapsed), WINDOW()); // How the usage decays, see `decayIsExact`
    assert used * elapsed <= cap * elapsed; // Step that leads to the last line
    assert (used - decayed - 1) * WINDOW() <= cap * elapsed;
}

/// Half a window takes half of a full cap
rule decayIsBoundedSatisfy(mathint used, mathint cap, mathint elapsed, mathint decayed) {
    require isFloor(decayed, used * (WINDOW() - elapsed), WINDOW()); // How the usage decays, see `decayIsExact`
    satisfy used == 10 && cap == 10 && elapsed == 43200 && decayed == 5;
}

/// Within a window: usdIn <= after - before + cap * elapsed / WINDOW + 1 (TokenBuyback.sol:393 to :401)
rule oneBuybackIsBounded(env e, address tokenIn, uint256 amountIn, uint256 amountOut) {
    require bothPricesOld(tokenIn); // Scenario: start of a transaction
    requireInvariant usageWithinCap();
    requireInvariant lastUpdateNotAhead(e.block.timestamp);
    mathint elapsed = e.block.timestamp - lastUpdate();
    require elapsed < WINDOW(); // Scenario: less than a window later. The next rule has the rest
    mathint used0 = usdConsumedInWindow();
    mathint cap = dailyCapUsd();
    // Divided like in the contract, so the solver sees the same terms
    mathint usdIn = amountIn * newPriceG[RESILIENT_ORACLE()][tokenIn] / ONE();
    mathint decayed = used0 * (WINDOW() - elapsed) / WINDOW();
    require (used0 - decayed - 1) * WINDOW() <= cap * elapsed; // Checked as `decayIsBounded`
    enforceCapAndDetectSlippage(e, tokenIn, amountIn, amountOut);
    mathint used1 = usdConsumedInWindow();
    assert usdIn * WINDOW() <= (used1 - used0 + 1) * WINDOW() + cap * elapsed;
}

/// More value goes in than the usage rises by
rule oneBuybackIsBoundedSatisfy(env e, address tokenIn, uint256 amountIn, uint256 amountOut) {
    require bothPricesOld(tokenIn); // Scenario: start of a transaction
    requireInvariant usageWithinCap();
    uint256 used0 = usdConsumedInWindow();
    mathint elapsed = e.block.timestamp - lastUpdate();
    enforceCapAndDetectSlippage(e, tokenIn, amountIn, amountOut);
    satisfy elapsed == 43200 && used0 == 8 * 10^18 && amountIn == 5 * 10^18
        && newPriceG[RESILIENT_ORACLE()][tokenIn] == 10^18 && usdConsumedInWindow() == 9 * 10^18;
}

/// The same bound a window or more later, where the usage is exactly the new input
rule oneBuybackIsBoundedAfterWindow(env e, address tokenIn, uint256 amountIn, uint256 amountOut) {
    require bothPricesOld(tokenIn); // Scenario: start of a transaction
    requireInvariant usageWithinCap();
    mathint elapsed = e.block.timestamp - lastUpdate();
    require elapsed >= WINDOW(); // Scenario: a window or more later
    mathint used0 = usdConsumedInWindow();
    mathint cap = dailyCapUsd();
    mathint usdIn = usdValue(amountIn, newPriceG[RESILIENT_ORACLE()][tokenIn]);
    enforceCapAndDetectSlippage(e, tokenIn, amountIn, amountOut);
    mathint used1 = usdConsumedInWindow();
    assert usdIn == used1;
    assert usdIn * WINDOW() <= (used1 - used0 + 1) * WINDOW() + cap * elapsed;
}

/// From a full cap to a full cap
rule oneBuybackIsBoundedAfterWindowSatisfy(env e, address tokenIn, uint256 amountIn, uint256 amountOut) {
    require bothPricesOld(tokenIn); // Scenario: start of a transaction
    uint256 used0 = usdConsumedInWindow();
    uint256 cap = dailyCapUsd();
    mathint elapsed = e.block.timestamp - lastUpdate();
    enforceCapAndDetectSlippage(e, tokenIn, amountIn, amountOut);
    satisfy elapsed == WINDOW() && cap == 10^18 && used0 == cap && usdConsumedInWindow() == cap;
}

/// One more buyback keeps the bound over a period. `total` is what was spent since the first buyback, included, `later`
/// the number of buybacks after it, `span` the time since it, and `used` the usage now. Plain arithmetic, no contract
/// code: the first requirement holds after the first buyback with `later` and `span` 0 (`capCheckRecordsUsage`), the
/// second is `oneBuybackIsBounded`
rule boundAddsUp(
    mathint total, mathint used, mathint later, mathint cap, mathint span, mathint usdIn, mathint used1, mathint elapsed
) {
    require total * WINDOW() <= (used + later) * WINDOW() + cap * span; // The bound so far
    require usdIn * WINDOW() <= (used1 - used + 1) * WINDOW() + cap * elapsed; // The step of the new buyback
    assert (total + usdIn) * WINDOW() <= (used1 + later + 1) * WINDOW() + cap * (span + elapsed);
}

/// The second buyback after a full cap, half a window later
rule boundAddsUpSatisfy(
    mathint total, mathint used, mathint later, mathint cap, mathint span, mathint usdIn, mathint used1, mathint elapsed
) {
    require total * WINDOW() <= (used + later) * WINDOW() + cap * span; // The bound so far
    require usdIn * WINDOW() <= (used1 - used + 1) * WINDOW() + cap * elapsed; // The step of the new buyback
    satisfy total == 10 && used == 10 && later == 0 && cap == 10 && span == 0 && usdIn == 5 && used1 == 10
        && elapsed == 43200;
}

/// Two buybacks less than a window apart can spend more than the cap together: 10 at the start, 9 after 90% of a
/// window, with a cap of 10. The comments in TokenBuyback.sol say any 24 hours stay within the cap
rule oneDayCanPassTheCapSatisfy(env e1, env e2, address tokenIn, uint256 amount1, uint256 amount2) {
    address oracle = RESILIENT_ORACLE();
    uint256 used0 = usdConsumedInWindow();
    uint256 cap = dailyCapUsd();
    enforceCapAndDetectSlippage(e1, tokenIn, amount1, amount1);
    enforceCapAndDetectSlippage(e2, tokenIn, amount2, amount2);
    satisfy used0 == 0 && cap == 10 * 10^18 && newPriceG[oracle][tokenIn] == 10^18 && amount1 == 10 * 10^18
        && amount2 == 9 * 10^18 && e2.block.timestamp - e1.block.timestamp == 77760 && dailyCapUsd() == cap;
}
