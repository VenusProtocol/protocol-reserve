import "../helpers/Rounding.spec";
import "../helpers/TargetInvariants.spec";
import "../helpers/AcmSummary.spec";
import "../helpers/MarketSummary.spec";
import "../helpers/DestinationSummary.spec";
import "../helpers/ReserveBookedInvariants.spec";

/*
 * ProtocolShareReserve.releaseFunds: who is paid how much, what stays booked, and exactly when it goes through.
 *
 * `releaseOne` (ReserveReleaseHarness.sol) releases one asset the way `releaseFunds` does for each entry of its list.
 * The exact rules use it to cover 4 targets over both schemas (`loop_iter` 4). The rules on `releaseFunds` itself cover
 * lists of up to 2 assets with 2 targets (`loop_iter` 2).
 *
 * Targets may revert, move their tokens on, pay the reserve and call back. Rules on exact shares set
 * `!targetCallsBackG`: a target that holds the role for `removeDistributionConfig` could remove a 0% target during the
 * release. The last target then takes a place the loop has passed, is not paid in this release, and its share stays
 * booked. The accounting rules allow this call back. Standard tokens.
 *
 * The live contract has more targets than these limits (18 on BNB Chain in December 2026). Longer lists are outside these
 * rules. Only the share arithmetic in ReserveShareMath.spec holds for any number.
 */

methods {
    function getUnreleasedFunds(address, ProtocolShareReserve.Schema, address, address)
        external returns (uint256) envfree;
}

/// Everything the reserve ever sent of this token, over all receivers
function sentByReserve(address token) returns mathint {
    return sum address to. tokenSentG[token][currentContract][to];
}

function isInSchema(ProtocolShareReserve.Schema schema, uint256 i) returns bool {
    return i < totalDistributions() && currentContract.distributionTargets[i].schema == schema;
}

/// Share of the target at position `i` of this schema, rounded down, or 0 when it is empty or in the other schema
function shareAt(ProtocolShareReserve.Schema schema, uint256 i, mathint amount) returns mathint {
    mathint share;
    if (!isInSchema(schema, i)) {
        return 0;
    }
    // Names the rounded quotient. One such number always exists
    require isFloor(share, amount * currentContract.distributionTargets[i].percentage, BPS());
    return share;
}

/// Whether paying the target at position `i` has to fail: the product overflows, or the share is not 0 and the token or
/// the target reverts. The reserve itself reverts as a target
function paymentFails(address comptroller, address asset, uint256 i) returns bool {
    if (i >= totalDistributions()) {
        return false;
    }
    ProtocolShareReserve.Schema schema = currentContract.distributionTargets[i].schema;
    address destination = currentContract.distributionTargets[i].destination;
    mathint product = assetsReserves(comptroller, asset, schema) * currentContract.distributionTargets[i].percentage;
    return product > max_uint256 || (product >= BPS()
        && (tokenFailsG[asset] || targetFailsG[destination] || destination == currentContract));
}

/// Facts checked in ReserveBooked.spec and ReserveTargets.spec
function useInvariants(address asset) {
    requireInvariant totalIsSumOfBooked(asset);
    requireInvariant balanceCoversBooked(asset);
    requireInvariant percentagesAddUp(ProtocolShareReserve.Schema.PROTOCOL_RESERVES);
    requireInvariant percentagesAddUp(ProtocolShareReserve.Schema.ADDITIONAL_REVENUE);
    requireInvariant targetsAreNonzero(ProtocolShareReserve.Schema.PROTOCOL_RESERVES);
    requireInvariant targetsAreNonzero(ProtocolShareReserve.Schema.ADDITIONAL_REVENUE);
}

/*
 * Payments, one asset and up to 4 targets
 */

/// Every address gets exactly its share of both schemas, each rounded down, and anyone who is not a target gets 0. It
/// is notified once per nonzero share, after it was paid, and not at all for a share of 0. `getUnreleasedFunds` is
/// checked in ReserveShareMath.spec (ProtocolShareReserve.sol, `_releaseFund`)
rule everyTargetGetsItsShare(env e, address comptroller, address asset, address destination) {
    requireInvariant targetsAreUnique(ProtocolShareReserve.Schema.PROTOCOL_RESERVES, destination);
    requireInvariant targetsAreUnique(ProtocolShareReserve.Schema.ADDITIONAL_REVENUE, destination);
    // Assumption: no target removes a target during the release, see the header
    require !targetCallsBackG;
    mathint share0 =
        getUnreleasedFunds(comptroller, ProtocolShareReserve.Schema.PROTOCOL_RESERVES, destination, asset);
    mathint share1 =
        getUnreleasedFunds(comptroller, ProtocolShareReserve.Schema.ADDITIONAL_REVENUE, destination, asset);
    mathint sent0 = tokenSentG[asset][currentContract][destination];
    mathint notices0 = noticesG[destination][comptroller][asset];
    releaseOne(e, comptroller, asset);
    mathint sent1 = tokenSentG[asset][currentContract][destination];
    assert sent1 == sent0 + share0 + share1;
    assert noticesG[destination][comptroller][asset] == notices0 + (share0 > 0 ? 1 : 0) + (share1 > 0 ? 1 : 0);
    assert share0 + share1 > 0 => sentAtNoticeG[destination][comptroller][asset] == sent1;
}

/// One target is listed in both schemas and paid twice, next to two more targets
rule everyTargetGetsItsShareSatisfy(env e, address comptroller, address asset, address destination) {
    mathint share0 =
        getUnreleasedFunds(comptroller, ProtocolShareReserve.Schema.PROTOCOL_RESERVES, destination, asset);
    mathint share1 =
        getUnreleasedFunds(comptroller, ProtocolShareReserve.Schema.ADDITIONAL_REVENUE, destination, asset);
    mathint notices0 = noticesG[destination][comptroller][asset];
    releaseOne(e, comptroller, asset);
    satisfy !targetCallsBackG && share0 > 0 && share1 > 0 && totalDistributions() == 4
        && noticesG[destination][comptroller][asset] == notices0 + 2;
}

/// One target that cannot be paid or notified stops the whole release: a token that reverts, a target that reverts, or
/// the reserve as its own target. This holds as designed, so such a target blocks every other one until its percentage
/// is 0 (ProtocolShareReserve.sol, `_releaseFund`)
rule failingTargetStopsTheRelease(env e, address comptroller, address asset, uint256 i) {
    // Assumption: no target removes a target during the release, see the header
    require !targetCallsBackG;
    bool fails = paymentFails(comptroller, asset, i);
    releaseOne@withrevert(e, comptroller, asset);
    bool ran = !lastReverted;
    assert fails => !ran;
}

/// The last of 4 targets fails, the token works, and nothing else is in the way
rule failingTargetStopsTheReleaseSatisfy(env e, address comptroller, address asset) {
    useInvariants(asset);
    bool lastFails = paymentFails(comptroller, asset, 3);
    bool othersWork = !paymentFails(comptroller, asset, 0) && !paymentFails(comptroller, asset, 1)
        && !paymentFails(comptroller, asset, 2);
    releaseOne@withrevert(e, comptroller, asset);
    satisfy lastReverted && lastFails && othersWork && !tokenFailsG[asset] && !targetCallsBackG
        && e.msg.value == 0 && currentContract._status == 1
        && targetFailsG[currentContract.distributionTargets[3].destination];
}

/*
 * Booked amounts, one asset and up to 4 targets
 */

/// Each schema's booked amount falls by exactly the shares of its own targets, and the total by both together
/// (ProtocolShareReserve.sol, `_releaseFund`)
rule releaseLowersBookedByShares(env e, address comptroller, address asset) {
    // Assumption: no target removes a target during the release, see the header
    require !targetCallsBackG;
    ProtocolShareReserve.Schema protocol = ProtocolShareReserve.Schema.PROTOCOL_RESERVES;
    ProtocolShareReserve.Schema additional = ProtocolShareReserve.Schema.ADDITIONAL_REVENUE;
    mathint protocol0 = assetsReserves(comptroller, asset, protocol);
    mathint additional0 = assetsReserves(comptroller, asset, additional);
    mathint total0 = totalAssetReserve(asset);
    mathint protocolShares = shareAt(protocol, 0, protocol0) + shareAt(protocol, 1, protocol0)
        + shareAt(protocol, 2, protocol0) + shareAt(protocol, 3, protocol0);
    mathint additionalShares = shareAt(additional, 0, additional0) + shareAt(additional, 1, additional0)
        + shareAt(additional, 2, additional0) + shareAt(additional, 3, additional0);
    releaseOne(e, comptroller, asset);
    assert assetsReserves(comptroller, asset, protocol) == protocol0 - protocolShares;
    assert assetsReserves(comptroller, asset, additional) == additional0 - additionalShares;
    assert totalAssetReserve(asset) == total0 - protocolShares - additionalShares;
}

/// Both schemas pay two targets each
rule releaseLowersBookedBySharesSatisfy(env e, address comptroller, address asset) {
    ProtocolShareReserve.Schema protocol = ProtocolShareReserve.Schema.PROTOCOL_RESERVES;
    ProtocolShareReserve.Schema additional = ProtocolShareReserve.Schema.ADDITIONAL_REVENUE;
    mathint protocol0 = assetsReserves(comptroller, asset, protocol);
    mathint additional0 = assetsReserves(comptroller, asset, additional);
    releaseOne(e, comptroller, asset);
    satisfy !targetCallsBackG && totalDistributions() == 4
        && shareAt(protocol, 0, protocol0) > 0 && shareAt(protocol, 1, protocol0) > 0
        && shareAt(additional, 2, additional0) > 0 && shareAt(additional, 3, additional0) > 0;
}

/// The booked amounts and the total fall by exactly what was sent, and the reserve's balance by no more than that, also
/// when a target removes a target (ProtocolShareReserve.sol, `_releaseFund`)
rule releaseLowersBookedByWhatWasSent(env e, address comptroller, address asset) {
    mathint protocol0 = assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.PROTOCOL_RESERVES);
    mathint additional0 = assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.ADDITIONAL_REVENUE);
    mathint total0 = totalAssetReserve(asset);
    mathint balance0 = tokenBalanceG[asset][currentContract];
    mathint sent0 = sentByReserve(asset);
    releaseOne(e, comptroller, asset);
    mathint protocol1 = assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.PROTOCOL_RESERVES);
    mathint additional1 = assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.ADDITIONAL_REVENUE);
    mathint sent = sentByReserve(asset) - sent0;
    assert total0 - totalAssetReserve(asset) == sent;
    assert (protocol0 - protocol1) + (additional0 - additional1) == sent;
    assert tokenBalanceG[asset][currentContract] >= balance0 - sent;
}

/// A target removes another one during the release
rule releaseLowersBookedByWhatWasSentSatisfy(env e, address comptroller, address asset) {
    uint256 length0 = totalDistributions();
    mathint sent0 = sentByReserve(asset);
    releaseOne(e, comptroller, asset);
    satisfy targetCallsBackG && totalDistributions() < length0 && sentByReserve(asset) > sent0;
}

/// A schema whose targets hold 0% keeps its booked amount (ProtocolShareReserve.sol, `_releaseFund`)
rule emptySchemaKeepsItsBooked(
    env e, address comptroller, address asset, ProtocolShareReserve.Schema schema
) {
    // The case this rule is about
    require percentageSum(schema) == 0;
    uint256 booked0 = assetsReserves(comptroller, asset, schema);
    releaseOne(e, comptroller, asset);
    assert assetsReserves(comptroller, asset, schema) == booked0;
}

/// The other schema pays out meanwhile
rule emptySchemaKeepsItsBookedSatisfy(
    env e, address comptroller, address asset, ProtocolShareReserve.Schema schema
) {
    uint256 sum0 = percentageSum(schema);
    uint256 booked0 = assetsReserves(comptroller, asset, schema);
    uint256 total0 = totalAssetReserve(asset);
    releaseOne(e, comptroller, asset);
    satisfy sum0 == 0 && booked0 > 0 && totalAssetReserve(asset) < total0;
}

/// A schema at 100% keeps less than the number of its targets after a release
/// (ProtocolShareReserve.sol, `_releaseFund`)
rule fullSchemaKeepsLessThanTargetCount(
    env e, address comptroller, address asset, ProtocolShareReserve.Schema schema
) {
    // The case this rule is about. At 0% everything stays, see `emptySchemaKeepsItsBooked`
    require percentageSum(schema) == 10000;
    // Assumption: no target removes a target during the release, see the header
    require !targetCallsBackG;
    mathint count = (isInSchema(schema, 0) ? 1 : 0) + (isInSchema(schema, 1) ? 1 : 0)
        + (isInSchema(schema, 2) ? 1 : 0) + (isInSchema(schema, 3) ? 1 : 0);
    releaseOne(e, comptroller, asset);
    assert assetsReserves(comptroller, asset, schema) < count;
}

/// Two targets leave 1
rule fullSchemaKeepsLessThanTargetCountSatisfy(
    env e, address comptroller, address asset, ProtocolShareReserve.Schema schema
) {
    uint256 sum0 = percentageSum(schema);
    uint256 booked0 = assetsReserves(comptroller, asset, schema);
    releaseOne(e, comptroller, asset);
    satisfy sum0 == 10000 && !targetCallsBackG && booked0 > 1 && assetsReserves(comptroller, asset, schema) == 1;
}

/*
 * When a release goes through
 */

/// All shares of this schema's first 4 targets together, each divided like in the contract
function allShares(ProtocolShareReserve.Schema schema, mathint amount) returns mathint {
    mathint share0 = isInSchema(schema, 0) ? amount * currentContract.distributionTargets[0].percentage / BPS() : 0;
    mathint share1 = isInSchema(schema, 1) ? amount * currentContract.distributionTargets[1].percentage / BPS() : 0;
    mathint share2 = isInSchema(schema, 2) ? amount * currentContract.distributionTargets[2].percentage / BPS() : 0;
    mathint share3 = isInSchema(schema, 3) ? amount * currentContract.distributionTargets[3].percentage / BPS() : 0;
    return share0 + share1 + share2 + share3;
}

/// With up to 4 targets the release of one asset goes through only when the lock is open, no value is sent and no
/// payment fails, see `paymentFails` (ProtocolShareReserve.sol, `_releaseFund`)
rule releaseOfOneAssetRunsOnlyWhenAllCanBePaid(env e, address comptroller, address asset) {
    // Assumption: no target removes a target during the release, see the header
    require !targetCallsBackG;
    bool fails = paymentFails(comptroller, asset, 0) || paymentFails(comptroller, asset, 1)
        || paymentFails(comptroller, asset, 2) || paymentFails(comptroller, asset, 3);
    bool open = currentContract._status != 2;
    releaseOne@withrevert(e, comptroller, asset);
    bool ran = !lastReverted;
    assert ran => open && e.msg.value == 0 && !fails;
}

/// A broken target with a share of 0 stops nothing, the other one is paid
rule releaseOfOneAssetRunsOnlyWhenAllCanBePaidSatisfy(env e, address comptroller, address asset) {
    useInvariants(asset);
    uint256 total0 = totalAssetReserve(asset);
    bool brokenIsEmpty = currentContract.distributionTargets[0].percentage == 0
        && targetFailsG[currentContract.distributionTargets[0].destination];
    releaseOne@withrevert(e, comptroller, asset);
    bool ran = !lastReverted;
    satisfy ran && !targetCallsBackG && totalDistributions() == 2 && brokenIsEmpty && totalAssetReserve(asset) < total0;
}

/// The other direction: it always goes through then. A booked amount of up to (2^256 - 1) / 10000 never overflows. The
/// shares never exceed what the reserve holds (ProtocolShareReserve.sol, `_releaseFund`)
rule releaseOfOneAssetRunsWhenAllCanBePaid(env e, address comptroller, address asset) {
    useInvariants(asset);
    // Assumption: no target removes a target during the release, see the header
    require !targetCallsBackG;
    // Scenario: the lock is open, no value is sent and no payment fails
    require currentContract._status != 2 && e.msg.value == 0;
    require !paymentFails(comptroller, asset, 0) && !paymentFails(comptroller, asset, 1)
        && !paymentFails(comptroller, asset, 2) && !paymentFails(comptroller, asset, 3);
    ProtocolShareReserve.Schema protocol = ProtocolShareReserve.Schema.PROTOCOL_RESERVES;
    ProtocolShareReserve.Schema additional = ProtocolShareReserve.Schema.ADDITIONAL_REVENUE;
    mathint protocol0 = assetsReserves(comptroller, asset, protocol);
    mathint additional0 = assetsReserves(comptroller, asset, additional);
    // Checked in ReserveShareMath.spec, `sharesOfAllTargetsFitTheBalance`, for products that do not overflow, as here
    require allShares(protocol, protocol0) <= protocol0 && allShares(additional, additional0) <= additional0;
    releaseOne@withrevert(e, comptroller, asset);
    assert !lastReverted;
}

/// Four targets are paid
rule releaseOfOneAssetRunsWhenAllCanBePaidSatisfy(env e, address comptroller, address asset) {
    useInvariants(asset);
    bool anyZero = currentContract.distributionTargets[0].percentage == 0
        || currentContract.distributionTargets[1].percentage == 0
        || currentContract.distributionTargets[2].percentage == 0
        || currentContract.distributionTargets[3].percentage == 0;
    uint256 total0 = totalAssetReserve(asset);
    releaseOne(e, comptroller, asset);
    satisfy !targetCallsBackG && totalDistributions() == 4 && !anyZero && totalAssetReserve(asset) < total0;
}

/// Anyone can release: the same conditions for `releaseFunds` with one asset and up to 2 targets. The caller is not one
/// of them (ProtocolShareReserve.sol, `releaseFunds`)
rule anyoneCanRelease(env e, address comptroller, address[] assets) {
    // Scope: one asset, see the header
    require assets.length == 1;
    useInvariants(assets[0]);
    // Assumption: no target removes a target during the release, see the header
    require !targetCallsBackG;
    bool fails = paymentFails(comptroller, assets[0], 0) || paymentFails(comptroller, assets[0], 1);
    bool open = currentContract._status != 2;
    releaseFunds@withrevert(e, comptroller, assets);
    bool ran = !lastReverted;
    assert ran <=> open && e.msg.value == 0 && !fails;
}

/// Someone who is neither the owner nor the manager releases
rule anyoneCanReleaseSatisfy(env e, address comptroller, address[] assets) {
    uint256 total0 = totalAssetReserve(assets[0]);
    releaseFunds(e, comptroller, assets);
    satisfy assets.length == 1 && totalAssetReserve(assets[0]) < total0 && e.msg.sender != currentContract._owner
        && e.msg.sender != currentContract._accessControlManager;
}

/// `releaseFunds` pays out whoever calls it: of a schema at 100% less than one unit per target stays booked, with up to
/// 2 targets (ProtocolShareReserve.sol, `releaseFunds`)
rule releaseFundsPaysOut(env e, address comptroller, address[] assets, ProtocolShareReserve.Schema schema) {
    // Scope: one asset, see the header
    require assets.length == 1;
    // Assumption: no target removes a target during the release, see the header
    require !targetCallsBackG;
    // The case this rule is about. At 0% everything stays, see `emptySchemaKeepsItsBooked`
    require percentageSum(schema) == 10000;
    releaseFunds(e, comptroller, assets);
    assert assetsReserves(comptroller, assets[0], schema) < 2;
}

/// A caller without any role, and two targets that leave 1
rule releaseFundsPaysOutSatisfy(env e, address comptroller, address[] assets, ProtocolShareReserve.Schema schema) {
    uint256 sum0 = percentageSum(schema);
    uint256 booked0 = assetsReserves(comptroller, assets[0], schema);
    releaseFunds(e, comptroller, assets);
    satisfy assets.length == 1 && sum0 == 10000 && !targetCallsBackG && booked0 > 1
        && assetsReserves(comptroller, assets[0], schema) == 1 && e.msg.sender != currentContract._owner;
}

/// With nothing booked for this pool and asset the release goes through and does nothing, even when the token and the
/// targets are broken (ProtocolShareReserve.sol, `_releaseFund`, `totalBalance == 0`)
rule releaseOfNothingDoesNothing(env e, address comptroller, address[] assets, address token, address account) {
    // Scope: one asset, see the header
    require assets.length == 1;
    // The case this rule is about
    require assetsReserves(comptroller, assets[0], ProtocolShareReserve.Schema.PROTOCOL_RESERVES) == 0;
    require assetsReserves(comptroller, assets[0], ProtocolShareReserve.Schema.ADDITIONAL_REVENUE) == 0;
    bool open = currentContract._status != 2;
    uint256 total0 = totalAssetReserve(token);
    uint256 length0 = totalDistributions();
    uint256 balance0 = tokenBalanceG[token][account];
    mathint notices0 = noticesG[account][comptroller][assets[0]];
    releaseFunds@withrevert(e, comptroller, assets);
    bool ran = !lastReverted;
    assert ran <=> open && e.msg.value == 0;
    assert ran => assetsReserves(comptroller, assets[0], ProtocolShareReserve.Schema.PROTOCOL_RESERVES) == 0
        && assetsReserves(comptroller, assets[0], ProtocolShareReserve.Schema.ADDITIONAL_REVENUE) == 0;
    assert totalAssetReserve(token) == total0 && totalDistributions() == length0
        && tokenBalanceG[token][account] == balance0 && noticesG[account][comptroller][assets[0]] == notices0;
}

/// Another pool has this asset booked, and the token fails
rule releaseOfNothingDoesNothingSatisfy(env e, address comptroller, address[] assets) {
    mathint booked = assetsReserves(comptroller, assets[0], ProtocolShareReserve.Schema.PROTOCOL_RESERVES)
        + assetsReserves(comptroller, assets[0], ProtocolShareReserve.Schema.ADDITIONAL_REVENUE);
    releaseFunds(e, comptroller, assets);
    satisfy assets.length == 1 && booked == 0 && totalAssetReserve(assets[0]) > 0 && tokenFailsG[assets[0]]
        && currentContract.distributionTargets[0].percentage > 0 && totalDistributions() > 0;
}

/*
 * Lists of up to 2 assets, the same one twice included
 */

/// Over the whole list, the booked amounts and the total of every asset fall by exactly what was sent of it, also when
/// a target removes a target (ProtocolShareReserve.sol, `releaseFunds`)
rule releaseOfListLowersBookedByWhatWasSent(env e, address comptroller, address[] assets, address asset) {
    // Scope: the limit in the header
    require assets.length <= 2;
    mathint booked0 = assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.PROTOCOL_RESERVES)
        + assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.ADDITIONAL_REVENUE);
    mathint total0 = totalAssetReserve(asset);
    mathint sent0 = sentByReserve(asset);
    releaseFunds(e, comptroller, assets);
    mathint booked1 = assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.PROTOCOL_RESERVES)
        + assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.ADDITIONAL_REVENUE);
    mathint sent = sentByReserve(asset) - sent0;
    assert total0 - totalAssetReserve(asset) == sent;
    assert booked0 - booked1 == sent;
}

/// Two different assets are both paid out
rule releaseOfListLowersBookedByWhatWasSentSatisfy(env e, address comptroller, address[] assets) {
    mathint first0 = sentByReserve(assets[0]);
    mathint second0 = sentByReserve(assets[1]);
    releaseFunds(e, comptroller, assets);
    satisfy assets.length == 2 && assets[0] != assets[1]
        && sentByReserve(assets[0]) > first0 && sentByReserve(assets[1]) > second0;
}

/// The same asset twice
rule releaseOfListLowersBookedByWhatWasSentTwiceSatisfy(env e, address comptroller, address[] assets) {
    mathint sent0 = sentByReserve(assets[0]);
    releaseFunds(e, comptroller, assets);
    satisfy assets.length == 2 && assets[0] == assets[1] && sentByReserve(assets[0]) > sent0;
}

/// With 2 targets one removes the other during `releaseFunds`
rule releaseOfListLowersBookedByWhatWasSentCallBackSatisfy(env e, address comptroller, address[] assets) {
    mathint sent0 = sentByReserve(assets[0]);
    uint256 length0 = totalDistributions();
    releaseFunds(e, comptroller, assets);
    satisfy assets.length == 1 && length0 == 2 && totalDistributions() == 1 && sentByReserve(assets[0]) > sent0;
}
