import "../helpers/BuybackInvariants.spec";

/*
 * TokenBuyback: the daily cap on the real `executeBuyback`, and who can change the usage.
 *
 * The exact usage after a buyback is in BuybackCapMath.spec, for the amounts shown in BuybackCapInput.spec.
 * Models: standard tokens (TokenSummary.spec), any permission answer (AcmSummary.spec), any price or a revert
 * (OracleSummary.spec), and a router that pulls, pays and calls back (RouterSummary.spec).
 *
 * Limits: no loops in the contract, `loop_iter` 3 covers strings up to 96 bytes. Router calldata of at most 320 bytes
 * (`hashing_length_bound`).
 */

/// After a buyback the usage is within the cap and dated now, also from a state where it was not
/// (TokenBuyback.sol:394, :397)
rule buybackStaysWithinCap(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    assert usdConsumedInWindow() <= dailyCapUsd();
    assert lastUpdate() == e.block.timestamp;
}

/// A router with a role lowers the cap during the buyback, and the lower one counts
rule buybackStaysWithinCapSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    uint256 cap0 = dailyCapUsd();
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy usdConsumedInWindow() > 0 && dailyCapUsd() < cap0;
}

/// No buyback without a fresh nonzero price for both tokens (TokenBuyback.sol:384 to :387)
rule failingPriceStopsBuyback(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    address oracle = RESILIENT_ORACLE();
    address base = BASE_ASSET();
    executeBuyback@withrevert(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    bool ran = !lastReverted;
    assert ran => !priceFailsG[oracle][tokenIn] && !priceFailsG[oracle][base];
    assert ran => newPriceG[oracle][tokenIn] != 0 && newPriceG[oracle][base] != 0;
    assert ran => priceRefreshedG[oracle][tokenIn] && priceRefreshedG[oracle][base];
}

/// Neither price was refreshed before
rule failingPriceStopsBuybackSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    address oracle = RESILIENT_ORACLE();
    bool fresh0 = priceRefreshedG[oracle][tokenIn] || priceRefreshedG[oracle][BASE_ASSET()];
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy !fresh0 && usdConsumedInWindow() > 0;
}

/// Over every function: only a permitted `executeBuyback` raises the usage, and only it or a permitted
/// `setDailyCapUsd` lowers it. `lastUpdate` changes only to now, in `executeBuyback` or the one `initialize`
rule usageChangesOnlyAsAllowed(env e, method f, calldataarg args) filtered { f -> canWrite(f) } {
    // A call back is one of these functions in its own transaction context, so it has its own turn here
    require !routerCallsBackG;
    // The proxy the code runs behind is a deployed contract. Without code, `initialize` could run a second time
    require nativeCodesize[currentContract] != 0;
    bool mayExecute = aclAllows(
        e.msg.sender, "executeBuyback(address,uint256,uint256,uint256,address,bytes,address)"
    );
    bool maySetCap = aclAllows(e.msg.sender, "setDailyCapUsd(uint256)");
    uint256 used0 = usdConsumedInWindow();
    uint256 last0 = lastUpdate();
    uint8 version0 = currentContract._initialized;
    f(e, args);
    bool initialized = currentContract._initialized > version0;
    assert usdConsumedInWindow() > used0 => isExecute(f) && mayExecute;
    assert usdConsumedInWindow() < used0 => (isExecute(f) && mayExecute) || (isSetCap(f) && maySetCap);
    assert lastUpdate() != last0 => lastUpdate() == e.block.timestamp
        && ((isExecute(f) && mayExecute) || initialized);
}

/// A lower cap lowers the usage
rule usageChangesOnlyAsAllowedSatisfy(env e, uint256 cap) {
    uint256 used0 = usdConsumedInWindow();
    setDailyCapUsd(e, cap);
    satisfy usdConsumedInWindow() < used0 && usdConsumedInWindow() > 0;
}
