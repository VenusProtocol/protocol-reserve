import "../helpers/BuybackInvariants.spec";

/*
 * TokenBuyback.executeBuyback: what it checks, how it calls the router, what it pays and what it records.
 *
 * The exact conditions under which it goes through are in BuybackSucceeds.spec, the cap in the BuybackCap specs.
 * Models: standard tokens (TokenSummary.spec), any permission answer (AcmSummary.spec), any price or a revert
 * (OracleSummary.spec), and a router that pulls, pays and calls back (RouterSummary.spec).
 *
 * Limits: no loops in the contract, `loop_iter` 3 covers strings up to 96 bytes. Router calldata of at most 320 bytes
 * (`hashing_length_bound`). Who is paid is shown for `DESTINATION` other than the buyback, which the constructor does
 * not check.
 */

/// A buyback runs only for a caller with the permission, before the deadline, with another token than the base asset,
/// an allowed router, and an amount the buyback holds (TokenBuyback.sol:246, `_validateBuyback`)
rule buybackNeedsEveryCheck(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    bool allowed = aclAllows(
        e.msg.sender, "executeBuyback(address,uint256,uint256,uint256,address,bytes,address)"
    );
    bool listed = allowedRouters(router);
    uint256 held = tokenBalanceG[tokenIn][currentContract];
    bool locked = currentContract._status == 2;
    executeBuyback@withrevert(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    bool ran = !lastReverted;
    assert ran => allowed;
    assert ran => e.block.timestamp <= deadline;
    assert ran => tokenIn != BASE_ASSET();
    assert ran => listed;
    assert ran => amountIn != 0 && amountIn <= held;
    assert ran => !locked && e.msg.value == 0;
}

/// A buyback of the whole balance in the last allowed second
rule buybackNeedsEveryCheckSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    uint256 held = tokenBalanceG[tokenIn][currentContract];
    executeBuyback@withrevert(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy !lastReverted && amountIn == held && deadline == e.block.timestamp && minOut > 0;
}

/// At least `minAmountOut` of the base asset goes to `DESTINATION`, and the buyback's own base asset stays as it was
/// (TokenBuyback.sol:264 to :270)
rule buybackPaysDestination(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    requireInvariant noAllowanceLeft();
    address base = BASE_ASSET();
    address destination = DESTINATION();
    // Assumption: the constructor does not check it
    require destination != currentContract;
    mathint sent0 = tokenSentG[base][currentContract][destination];
    uint256 held0 = tokenBalanceG[base][currentContract];
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    assert tokenSentG[base][currentContract][destination] - sent0 >= minOut;
    assert tokenBalanceG[base][currentContract] == held0;
}

/// The buyback held base asset before, and the router paid more than asked
rule buybackPaysDestinationSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    requireInvariant noAllowanceLeft();
    address base = BASE_ASSET();
    address destination = DESTINATION();
    mathint sent0 = tokenSentG[base][currentContract][destination];
    uint256 held0 = tokenBalanceG[base][currentContract];
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy destination != currentContract && held0 > 0 && minOut > 0
        && tokenSentG[base][currentContract][destination] - sent0 > minOut;
}

/// The router is called once, the one that was given, with the calldata that was given (TokenBuyback.sol:257)
rule buybackCallsRouterOnce(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    mathint calls0 = routerCallsG;
    bytes32 dataHash = keccak256(data);
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    assert routerCallsG == calls0 + 1;
    assert routerTargetG == router;
    assert routerDataHashG == dataHash;
}

rule buybackCallsRouterOnceSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    mathint calls0 = routerCallsG;
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy routerCallsG == calls0 + 1 && data.length == 68 && routerTargetG == router;
}

/// The router's allowance is 0 afterwards, whatever it was before and however much was used (TokenBuyback.sol:258)
rule buybackClearsAllowance(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    assert tokenAllowanceG[tokenIn][currentContract][router] == 0;
}

/// The router used nothing of its allowance
rule buybackClearsAllowanceSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    mathint sent0 = tokenSentG[tokenIn][currentContract][router];
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy tokenSentG[tokenIn][currentContract][router] == sent0
        && tokenAllowanceG[tokenIn][currentContract][router] == 0;
}

/// The recorded balances of both tokens follow the real ones, and no other record changes
/// (TokenBuyback.sol, the two writes of `assetsReserves` in `executeBuyback`)
rule buybackRecordsBalances(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c,
    address other
) {
    uint256 recorded0 = assetsReserves(other);
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    assert assetsReserves(tokenIn) == tokenBalanceG[tokenIn][currentContract];
    assert assetsReserves(BASE_ASSET()) == tokenBalanceG[BASE_ASSET()][currentContract];
    assert other != tokenIn && other != BASE_ASSET() => assetsReserves(other) == recorded0;
}

/// Both records change
rule buybackRecordsBalancesSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    uint256 recordedIn0 = assetsReserves(tokenIn);
    uint256 recordedBase0 = assetsReserves(BASE_ASSET());
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy assetsReserves(tokenIn) > 0 && assetsReserves(tokenIn) < recordedIn0
        && assetsReserves(BASE_ASSET()) > recordedBase0;
}
