import "TokenSummary.spec";

/*
 * The router a TokenBuyback calls with calldata the operator chose.
 *
 * The router may revert, pull any amount of one token up to its allowance and the buyback's balance, pay the buyback any
 * amount of any token (the input token and the base asset included), change every other balance, and call back.
 * Several pulls of one token add up to one pull. `routerTokenG` is any token: a pull of a token without an allowance is
 * 0. A router that is itself a token is left out, since a call to a token could move the buyback's whole balance.
 * `tokenSentG` books a pull under the router, because its allowance was used. The router may have the tokens sent to
 * any account, for example a pool. The contract does not check that account, so no rule says who receives a pull.
 *
 * Calls into ProtocolShareReserve and the distributor can only send tokens to the buyback, which is covered. A release
 * that also notifies the buyback reverts on the buyback's lock.
 * Calls back into the buyback: the functions with the reentrancy lock revert. Of the others only `setDailyCapUsd` and
 * `setSlippageEventUsd` change something `executeBuyback` reads after the router call, so they run for real here, from
 * any sender. The rest write only the router list, the owner and the manager. All of them need the owner or a role.
 *
 * Limit: one call back per buyback. A rule about a router without any role sets `!routerCallsBackG`.
 */

methods {
    function AddressUpgradeable.functionCall(address target, bytes memory data) internal returns (bytes memory)
        => routerCall(target, data);
}

persistent ghost bool routerFailsG;
persistent ghost bool routerCallsBackG;
/// The token the router pulls
persistent ghost address routerTokenG;
/// Number of router calls, and the last target and calldata hash
ghost mathint routerCallsG;
ghost address routerTargetG;
ghost bytes32 routerDataHashG;

function routerCall(address router, bytes data) returns bytes {
    bytes returned;
    if (routerFailsG) {
        revert();
    }
    routerCallsG = routerCallsG + 1;
    routerTargetG = router;
    routerDataHashG = keccak256(data);

    uint256 pulled;
    // The token lets the router take no more than this, see the note on one pull above
    require pulled <= tokenAllowanceG[routerTokenG][currentContract][router];
    require pulled <= tokenBalanceG[routerTokenG][currentContract];
    tokenSpendAllowance(routerTokenG, currentContract, router, pulled);
    tokenBalanceG[routerTokenG][currentContract] =
        assert_uint256(tokenBalanceG[routerTokenG][currentContract] - pulled);
    // Booked under the router whoever receives the tokens, see the note above
    tokenSentG[routerTokenG][currentContract][router] = tokenSentG[routerTokenG][currentContract][router] + pulled;

    havoc tokenBalanceG assuming forall address token.
        tokenBalanceG@new[token][currentContract] >= tokenBalanceG@old[token][currentContract];
    if (routerCallsBackG) {
        setterFromCallBack();
    }
    return returned;
}

/// Reverts inside are caught by the router, which then goes on
function setterFromCallBack() {
    env e;
    uint256 value;
    bool changesCap;
    if (changesCap) {
        setDailyCapUsd@withrevert(e, value);
    } else {
        setSlippageEventUsd@withrevert(e, value);
    }
}
