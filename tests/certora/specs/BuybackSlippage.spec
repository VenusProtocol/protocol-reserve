import "../helpers/BuybackInvariants.spec";
import "../helpers/Rounding.spec";

/*
 * TokenBuyback._enforceCapAndDetectSlippage: when `AbnormalSlippage` is emitted, and that it never blocks a buyback.
 *
 * The check runs for real, on its own, through TokenBuybackHarness, and once inside `executeBuyback`. The event is
 * seen through a log hook. The oracle gives any price or reverts, and unrelated prices before and after a refresh
 * (OracleSummary.spec). The amounts in the event data are not checked, only its indexed token.
 *
 * Limits: no loops, `loop_iter` 3 covers strings up to 96 bytes. Router calldata of at most 320 bytes
 * (`hashing_length_bound`).
 */

/// keccak256 of `AbnormalSlippage(address,uint256,uint256,uint256,uint256)`
definition SLIPPAGE_EVENT() returns bytes32 =
    to_bytes32(0x83e07bcf8abf16c91dd73e63ada0c83d5e0d7f2b152b0222bf686add2c7cac14);

/// Number of `AbnormalSlippage` events, and the token of the last one
ghost mathint slippageEventsG;
ghost bytes32 slippageTokenG;

hook LOG2(uint offset, uint length, bytes32 topic, bytes32 token) {
    if (topic == SLIPPAGE_EVENT() && executingContract == currentContract) {
        slippageEventsG = slippageEventsG + 1;
        slippageTokenG = token;
    }
}

/// Value in USD, rounded down. The quotient always exists and is unique, so this restricts nothing
function usdValue(uint256 amount, uint256 price) returns mathint {
    mathint value;
    require isFloor(value, amount * price, ONE());
    return value;
}

/// The event comes exactly when the input was worth more than the output by more than the threshold, once and for the
/// input token (TokenBuyback.sol:403 to :408)
rule slippageEventIsExact(env e, address tokenIn, uint256 amountIn, uint256 amountOut) {
    address oracle = RESILIENT_ORACLE();
    address base = BASE_ASSET();
    // Scenario: start of a transaction, so a skipped refresh reads an unrelated old price
    require !priceRefreshedG[oracle][tokenIn] && !priceRefreshedG[oracle][base];
    mathint usdIn = usdValue(amountIn, newPriceG[oracle][tokenIn]);
    mathint usdOut = usdValue(amountOut, newPriceG[oracle][base]);
    mathint threshold = slippageEventUsd();
    mathint events0 = slippageEventsG;
    enforceCapAndDetectSlippage(e, tokenIn, amountIn, amountOut);
    assert usdIn - usdOut > threshold
        => slippageEventsG == events0 + 1 && slippageTokenG == to_bytes32(assert_uint256(tokenIn));
    assert usdIn - usdOut <= threshold => slippageEventsG == events0;
}

/// One unit above the threshold
rule slippageEventIsExactSatisfy(env e, address tokenIn, uint256 amountIn, uint256 amountOut) {
    address oracle = RESILIENT_ORACLE();
    mathint events0 = slippageEventsG;
    uint256 threshold = slippageEventUsd();
    enforceCapAndDetectSlippage(e, tokenIn, amountIn, amountOut);
    satisfy slippageEventsG == events0 + 1 && threshold == 10^18 && newPriceG[oracle][tokenIn] == 10^18
        && newPriceG[oracle][BASE_ASSET()] == 10^18 && amountIn == 3 * 10^18 && amountOut == 2 * 10^18 - 1;
}

/// The threshold never decides whether the check goes through: from one state, it goes through with one threshold
/// exactly when it does with any other (TokenBuyback.sol:403 to :408)
rule slippageNeverBlocks(
    env e, env eSet, address tokenIn, uint256 amountIn, uint256 amountOut, uint256 otherThreshold
) {
    storage start = lastStorage;
    enforceCapAndDetectSlippage@withrevert(e, tokenIn, amountIn, amountOut);
    bool ran = !lastReverted;
    uint256 used = usdConsumedInWindow();
    setSlippageEventUsd(eSet, otherThreshold) at start;
    enforceCapAndDetectSlippage@withrevert(e, tokenIn, amountIn, amountOut);
    bool ranWithOther = !lastReverted;
    assert ran <=> ranWithOther;
    assert ran => usdConsumedInWindow() == used;
}

/// One threshold gives the event, the other one does not, and both go through
rule slippageNeverBlocksSatisfy(
    env e, env eSet, address tokenIn, uint256 amountIn, uint256 amountOut, uint256 otherThreshold
) {
    storage start = lastStorage;
    mathint events0 = slippageEventsG;
    enforceCapAndDetectSlippage(e, tokenIn, amountIn, amountOut);
    mathint events = slippageEventsG - events0;
    setSlippageEventUsd(eSet, otherThreshold) at start;
    enforceCapAndDetectSlippage(e, tokenIn, amountIn, amountOut);
    satisfy events == 1 && slippageEventsG == events0;
}

/// A whole buyback at a loss settles and emits the event: the base asset is paid out
rule buybackAtLossSettlesSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    address destination = DESTINATION();
    mathint events0 = slippageEventsG;
    mathint sent0 = tokenSentG[BASE_ASSET()][currentContract][destination];
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy slippageEventsG == events0 + 1 && tokenSentG[BASE_ASSET()][currentContract][destination] > sent0;
}
