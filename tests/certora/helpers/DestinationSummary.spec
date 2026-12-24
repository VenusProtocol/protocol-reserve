import "TokenSummary.spec";

/*
 * A distribution target of ProtocolShareReserve, as `releaseFunds` calls it after paying it.
 *
 * The target may revert, move its own tokens anywhere, make any other contract send tokens to the reserve, and call
 * back into the reserve. It cannot take tokens out of the reserve: the reserve never gives an allowance.
 *
 * Calls back: `addOrUpdateDistributionConfigs`, `releaseFunds` and `updateAssetsState` revert, because the reentrancy
 * lock is closed. Of the functions without a lock only `removeDistributionConfig` changes anything `releaseFunds` reads
 * (the list of targets), so it runs for real here, from any sender. The others write only the registries, the loop
 * limit, the owner and the manager. All of them need the owner or a role.
 *
 * Limit: one call back per payment. A rule about a target without any role sets `!targetCallsBackG`.
 */

methods {
    function _.updateAssetsState(address comptroller, address asset) external with (env e)
        => targetNotified(calledContract, e.msg.sender, comptroller, asset) expect void;
}

persistent ghost mapping(address => bool) targetFailsG;
persistent ghost bool targetCallsBackG;
/// Per target, comptroller and asset: how often the target was notified
ghost mapping(address => mapping(address => mapping(address => mathint))) noticesG;
/// Per target, comptroller and asset: what the reserve had sent the target at the last notice
ghost mapping(address => mapping(address => mapping(address => mathint))) sentAtNoticeG;

function targetNotified(address target, address caller, address comptroller, address asset) {
    // The reserve has no function with these two arguments and no fallback, so as its own target it reverts
    if (target == currentContract || targetFailsG[target]) {
        revert();
    }
    noticesG[target][comptroller][asset] = noticesG[target][comptroller][asset] + 1;
    sentAtNoticeG[target][comptroller][asset] = tokenSentG[asset][caller][target];
    havoc tokenBalanceG assuming forall address token.
        tokenBalanceG@new[token][currentContract] >= tokenBalanceG@old[token][currentContract];
    if (targetCallsBackG) {
        removeTargetFromCallBack();
    }
}

/// Reverts inside are caught by the target, which then goes on
function removeTargetFromCallBack() {
    env e;
    ProtocolShareReserve.Schema schema;
    address destination;
    removeDistributionConfig@withrevert(e, schema, destination);
}
