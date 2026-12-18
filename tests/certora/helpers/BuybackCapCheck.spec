/*
 * The cap and slippage check of `executeBuyback`, replaced by one that writes down what it was given and may revert.
 *
 * For rules about everything around the check. The check itself is run for real in BuybackCapMath.spec and
 * BuybackSlippage.spec. It moves no token. Rules that use this file say nothing about the usage or `lastUpdate`.
 */

methods {
    function _._enforceCapAndDetectSlippage(address tokenIn, uint256 actualAmountIn, uint256 amountOut) internal
        => capCheck(tokenIn, actualAmountIn, amountOut) expect void;
}

persistent ghost bool capCheckFailsG;
/// Number of checks, and what the last one was given
ghost mathint capChecksG;
ghost address checkedTokenG;
ghost uint256 checkedInG;
ghost uint256 checkedOutG;

function capCheck(address tokenIn, uint256 actualAmountIn, uint256 amountOut) {
    if (capCheckFailsG) {
        revert();
    }
    capChecksG = capChecksG + 1;
    checkedTokenG = tokenIn;
    checkedInG = actualAmountIn;
    checkedOutG = amountOut;
}
