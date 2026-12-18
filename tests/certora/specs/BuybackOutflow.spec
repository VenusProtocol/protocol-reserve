import "../helpers/BuybackInvariants.spec";

/*
 * TokenBuyback: every way a token can leave, and the exact behaviour of `forwardBaseAsset` and `sweepToken`.
 *
 * Tokens leave only as a pull of the named router in `executeBuyback`, as base asset to `DESTINATION`, or through the
 * owner's `sweepToken`. `tokenSentG` counts what the buyback sent to each account. A pull counts under the
 * router that made it, whoever receives the tokens.
 * Models: standard tokens (TokenSummary.spec), any permission answer (AcmSummary.spec), any price or a revert
 * (OracleSummary.spec), and a router that pulls, pays and calls back (RouterSummary.spec).
 *
 * Limits: no loops in the contract, `loop_iter` 3 covers strings up to 96 bytes. Router calldata of at most 320 bytes
 * (`hashing_length_bound`).
 */

methods {
    function owner() external returns (address) envfree;
}

/// Over every function: who can make a token leave, which token, and to whom. For a pull, `to` is the
/// router that made it
rule tokensLeaveOnlyAsAllowed(env e, method f, calldataarg args, address token, address to)
    filtered { f -> canWrite(f) }
{
    requireInvariant noAllowanceLeft();
    bool mayExecute = aclAllows(
        e.msg.sender, "executeBuyback(address,uint256,uint256,uint256,address,bytes,address)"
    );
    bool mayForward = aclAllows(e.msg.sender, "forwardBaseAsset(address,uint256)");
    bool listed = allowedRouters(to);
    address owner0 = owner();
    mathint sent0 = tokenSentG[token][currentContract][to];
    uint256 held0 = tokenBalanceG[token][currentContract];
    f(e, args);
    bool baseToDestination = token == BASE_ASSET() && to == DESTINATION();
    assert tokenSentG[token][currentContract][to] != sent0 =>
        (isExecute(f) && mayExecute && (baseToDestination || (listed && token != BASE_ASSET())))
        || (isForward(f) && mayForward && baseToDestination)
        || (isSweep(f) && e.msg.sender == owner0);
    assert tokenBalanceG[token][currentContract] < held0 => isExecute(f) || isForward(f) || isSweep(f);
}

/// A forward by a caller with the permission who is not the owner
rule tokensLeaveOnlyAsAllowedSatisfy(env e, address c, uint256 amount) {
    requireInvariant noAllowanceLeft();
    mathint sent0 = tokenSentG[BASE_ASSET()][currentContract][DESTINATION()];
    forwardBaseAsset(e, c, amount);
    satisfy tokenSentG[BASE_ASSET()][currentContract][DESTINATION()] > sent0 && e.msg.sender != owner();
}

/// In a buyback the named router pulls at most `amountIn` of `tokenIn`, to any account. Besides that only the base
/// asset moves, to `DESTINATION`, and no other token falls (TokenBuyback.sol:256, :269)
rule buybackSpendsAtMostAmountIn(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c,
    address token, address to
) {
    requireInvariant noAllowanceLeft();
    mathint sent0 = tokenSentG[token][currentContract][to];
    mathint held0 = tokenBalanceG[token][currentContract];
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    mathint sent = tokenSentG[token][currentContract][to] - sent0;
    mathint held1 = tokenBalanceG[token][currentContract];
    bool routerPull = token == tokenIn && to == router;
    bool payout = token == BASE_ASSET() && to == DESTINATION();
    assert routerPull => sent >= 0 && sent <= amountIn;
    assert !routerPull && !payout => sent == 0;
    assert token == tokenIn => held1 >= held0 - amountIn;
    assert token != tokenIn => held1 >= held0;
}

/// The router takes the full amount
rule buybackSpendsAtMostAmountInSatisfy(
    env e, address tokenIn, uint256 amountIn, uint256 minOut, uint256 deadline, address router, bytes data, address c
) {
    requireInvariant noAllowanceLeft();
    mathint held0 = tokenBalanceG[tokenIn][currentContract];
    executeBuyback(e, tokenIn, amountIn, minOut, deadline, router, data, c);
    satisfy tokenBalanceG[tokenIn][currentContract] == held0 - amountIn && amountIn > 0 && held0 > amountIn;
}

/// `forwardBaseAsset` goes through exactly for a caller with the permission and an amount the buyback holds, or for
/// amount 0. It sends exactly the amount to `DESTINATION` and records the new balance (TokenBuyback.sol:289 to :302)
rule forwardBaseAssetIsExact(env e, address c, uint256 amount) {
    address base = BASE_ASSET();
    address destination = DESTINATION();
    bool allowed = aclAllows(e.msg.sender, "forwardBaseAsset(address,uint256)");
    bool locked = currentContract._status == 2;
    mathint held0 = tokenBalanceG[base][currentContract];
    mathint sent0 = tokenSentG[base][currentContract][destination];
    forwardBaseAsset@withrevert(e, c, amount);
    bool ran = !lastReverted;
    bool canSend = amount <= held0 && destination != 0 && !tokenFailsG[base];
    assert ran <=> allowed && !locked && e.msg.value == 0 && (amount == 0 || canSend);
    assert ran => tokenSentG[base][currentContract][destination] == sent0 + amount;
    assert ran && destination != currentContract => tokenBalanceG[base][currentContract] == held0 - amount;
    assert ran && amount != 0 => assetsReserves(base) == tokenBalanceG[base][currentContract];
}

rule forwardBaseAssetIsExactSatisfy(env e, address c, uint256 amount) {
    address base = BASE_ASSET();
    uint256 held0 = tokenBalanceG[base][currentContract];
    forwardBaseAsset(e, c, amount);
    satisfy amount > 0 && amount < held0 && DESTINATION() != currentContract
        && assetsReserves(base) == held0 - amount;
}

/// `forwardBaseAsset` changes no other record or balance of the buyback, and amount 0 changes nothing
/// (TokenBuyback.sol:292)
rule forwardBaseAssetChangesNothingElse(env e, address c, uint256 amount, address token) {
    uint256 recorded0 = assetsReserves(token);
    uint256 held0 = tokenBalanceG[token][currentContract];
    forwardBaseAsset(e, c, amount);
    assert amount == 0 || token != BASE_ASSET()
        => assetsReserves(token) == recorded0 && tokenBalanceG[token][currentContract] == held0;
}

/// Amount 0 leaves even a record that is behind the balance
rule forwardBaseAssetChangesNothingElseSatisfy(env e, address c) {
    address base = BASE_ASSET();
    uint256 recorded0 = assetsReserves(base);
    forwardBaseAsset(e, c, 0);
    satisfy assetsReserves(base) == recorded0 && recorded0 > 0 && recorded0 < tokenBalanceG[base][currentContract];
}

/// `sweepToken` goes through exactly for the owner with a nonzero token, receiver and amount the buyback holds. It
/// sends exactly the amount and records the new balance (TokenBuyback.sol:332 to :345)
rule sweepTokenIsExact(env e, address token, address to, uint256 amount) {
    address owner0 = owner();
    bool locked = currentContract._status == 2;
    mathint held0 = tokenBalanceG[token][currentContract];
    mathint sent0 = tokenSentG[token][currentContract][to];
    sweepToken@withrevert(e, token, to, amount);
    bool ran = !lastReverted;
    assert ran <=> e.msg.sender == owner0 && !locked && e.msg.value == 0 && token != 0 && to != 0 && amount != 0
        && amount <= held0 && !tokenFailsG[token];
    assert ran => tokenSentG[token][currentContract][to] == sent0 + amount;
    assert ran && to != currentContract => tokenBalanceG[token][currentContract] == held0 - amount;
    assert ran => assetsReserves(token) == tokenBalanceG[token][currentContract];
}

/// A part of the base asset
rule sweepTokenIsExactSatisfy(env e, address token, address to, uint256 amount) {
    uint256 held0 = tokenBalanceG[token][currentContract];
    sweepToken(e, token, to, amount);
    satisfy token == BASE_ASSET() && amount < held0 && to != currentContract && assetsReserves(token) == held0 - amount
        && e.msg.sender != 0;
}

/// `sweepToken` changes no record or balance of another token
rule sweepTokenChangesNothingElse(env e, address token, address to, uint256 amount, address other) {
    uint256 recorded0 = assetsReserves(other);
    uint256 held0 = tokenBalanceG[other][currentContract];
    sweepToken(e, token, to, amount);
    assert other != token => assetsReserves(other) == recorded0 && tokenBalanceG[other][currentContract] == held0;
}

rule sweepTokenChangesNothingElseSatisfy(env e, address token, address to, uint256 amount, address other) {
    uint256 recorded0 = assetsReserves(token);
    sweepToken(e, token, to, amount);
    satisfy other != token && assetsReserves(other) > 0 && assetsReserves(token) != recorded0;
}
