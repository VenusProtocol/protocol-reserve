import "../helpers/AcmSummary.spec";
import "../helpers/TokenSummary.spec";
import "../helpers/BuybackSetup.spec";
import "../helpers/BuybackCapCheck.spec";

/*
 * TokenBuyback.executeBuyback: the exact conditions under which it goes through.
 *
 * The outcome of the router call has to be known before the call, so this spec has its own router: it may revert, pulls
 * `pulledG` of the input token, pays back `paidBackG` of it and pays `paidOutG` of the base asset. It does not call
 * back, and other tokens stay as they are. The router in RouterSummary.spec does more and is used by all other specs.
 * The cap and slippage check either passes or reverts here (BuybackCapCheck.spec). When it passes is stated exactly in
 * BuybackCapMath.spec, `capCheckRunsExactlyWhen`.
 *
 * Limits: no loops in the contract, `loop_iter` 3 covers strings up to 96 bytes. Router calldata of at most 320 bytes
 * (`hashing_length_bound`).
 */

methods {
    function AddressUpgradeable.functionCall(address target, bytes memory data) internal returns (bytes memory)
        => knownRouterCall(target);
}

persistent ghost address inputTokenG;
persistent ghost bool knownRouterFailsG;
persistent ghost uint256 pulledG;
persistent ghost uint256 paidBackG;
persistent ghost uint256 paidOutG;

function knownRouterCall(address router) returns bytes {
    bytes returned;
    if (knownRouterFailsG) {
        revert();
    }
    address base = BASE_ASSET();
    // Reverts when the buyback approved less than the router pulls
    tokenSpendAllowance(inputTokenG, currentContract, router, pulledG);
    // Balances of a standard token fit in uint256
    tokenBalanceG[inputTokenG][currentContract] =
        require_uint256(tokenBalanceG[inputTokenG][currentContract] - pulledG + paidBackG);
    tokenBalanceG[base][currentContract] = require_uint256(tokenBalanceG[base][currentContract] + paidOutG);
    return returned;
}

/// A buyback goes through exactly when every check passes, the router works and pays at least the minimum, and the cap
/// check passes. A router that sends back more input token than it pulled makes the subtraction for `actualAmountIn`
/// revert (TokenBuyback.sol, `executeBuyback`)
rule buybackRunsExactlyWhen(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    address base = BASE_ASSET();
    bool allowed = aclAllows(
        e.msg.sender, "executeBuyback(address,uint256,uint256,uint256,address,bytes,address)"
    );
    bool listed = allowedRouters(router);
    uint256 held = tokenBalanceG[tokenIn][currentContract];
    bool locked = currentContract._status == 2;
    bool destinationSet = DESTINATION() != 0;
    // The model above speaks about the input token of this call
    require inputTokenG == tokenIn;
    // The token lets the router take no more than it was approved for
    require pulledG <= amountIn;
    bool checked = allowed && !locked && e.msg.value == 0 && e.block.timestamp <= deadline && tokenIn != base && listed
        && amountIn != 0 && amountIn <= held;
    executeBuyback@withrevert(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    bool ran = !lastReverted;
    assert ran <=> checked && !tokenFailsG[tokenIn] && !knownRouterFailsG
        && paidBackG <= pulledG
        && paidOutG >= minOut && (paidOutG == 0 || (destinationSet && !tokenFailsG[base]))
        && !capCheckFailsG;
}

rule buybackRunsExactlyWhenSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    require inputTokenG == tokenIn; // The model above speaks about the input token of this call
    executeBuyback@withrevert(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy !lastReverted && minOut > 0 && paidOutG > minOut && pulledG < amountIn && paidBackG > 0
        && paidBackG < pulledG;
}
