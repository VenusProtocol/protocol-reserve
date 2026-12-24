import "../helpers/BuybackInvariants.spec";
import "../helpers/BuybackCapCheck.spec";

/*
 * TokenBuyback.executeBuyback: what it gives the cap and slippage check, and that it leaves the usage to the check.
 *
 * The check is replaced by one that writes down its arguments (BuybackCapCheck.spec), so a wrong amount shows up here.
 * What the check does with them is in BuybackCapMath.spec and BuybackSlippage.spec, where it runs for real.
 * Other models: TokenSummary.spec, AcmSummary.spec and RouterSummary.spec.
 *
 * Limits: no loops in the contract, `loop_iter` 3 covers strings up to 96 bytes. Router calldata of at most 320 bytes
 * (`hashing_length_bound`).
 */

/// The check runs once per buyback, on the amount of input token that really left and the amount of base asset that
/// went to `DESTINATION` (TokenBuyback.sol, `actualAmountIn`, `amountOut`)
rule capCheckUsesRealAmounts(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    requireInvariant noAllowanceLeft();
    address base = BASE_ASSET();
    address destination = DESTINATION();
    mathint checks0 = capChecksG;
    uint256 held0 = tokenBalanceG[tokenIn][currentContract];
    mathint sent0 = tokenSentG[base][currentContract][destination];
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    assert capChecksG == checks0 + 1;
    assert checkedTokenG == tokenIn;
    assert checkedInG == held0 - tokenBalanceG[tokenIn][currentContract];
    assert checkedOutG == tokenSentG[base][currentContract][destination] - sent0;
}

/// The router used a part of the amount it could take
rule capCheckUsesRealAmountsSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    requireInvariant noAllowanceLeft();
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy checkedInG > 0 && checkedInG < amountIn && checkedOutG > 0 && DESTINATION() != currentContract;
}

/// A buyback whose cap check reverts does not go through (TokenBuyback.sol:397)
rule failingCapCheckStopsBuyback(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    executeBuyback@withrevert(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    bool ran = !lastReverted;
    assert ran => !capCheckFailsG;
}

/// The caller, the router and the tokens are fine, and the cap check fails
rule failingCapCheckStopsBuybackSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    bool allowed = aclAllows(
        e.msg.sender, "executeBuyback(address,uint256,uint256,uint256,address,bytes,address)"
    );
    bool ready = allowed && allowedRouters(router) && currentContract._status == 1 && tokenIn != BASE_ASSET()
        && amountIn > 0 && amountIn <= tokenBalanceG[tokenIn][currentContract];
    executeBuyback@withrevert(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    bool reverted = lastReverted;
    satisfy reverted && capCheckFailsG && ready && e.msg.value == 0 && e.block.timestamp <= deadline
        && !routerFailsG && !tokenFailsG[tokenIn] && !tokenFailsG[BASE_ASSET()] && minOut == 0;
}

/// `executeBuyback` itself changes neither the usage nor `lastUpdate`, so the check starts from the stored values. The
/// check is replaced here by a model that writes neither, so any change would come from the code around it
rule onlyCapCheckWritesUsage(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    // A call back to `setDailyCapUsd` can lower the usage
    require !routerCallsBackG;
    uint256 used0 = usdConsumedInWindow();
    uint256 last0 = lastUpdate();
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    assert usdConsumedInWindow() == used0;
    assert lastUpdate() == last0;
}

/// There is usage from an earlier time, and the buyback sells something
rule onlyCapCheckWritesUsageSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    // Same as in the rule above
    require !routerCallsBackG;
    uint256 used0 = usdConsumedInWindow();
    uint256 last0 = lastUpdate();
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy used0 > 0 && last0 < e.block.timestamp && checkedInG > 0;
}
