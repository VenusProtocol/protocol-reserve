import "../helpers/MarketSummary.spec";
import "../helpers/ReserveBookedInvariants.spec";
import "../helpers/AcmSummary.spec";
import "../helpers/DestinationSummary.spec";

/*
 * ProtocolShareReserve.updateAssetsState: which income is booked, where, and exactly when the call goes through.
 *
 * vTokens call it while they accrue interest and liquidate, so a revert here stops a market. The comptroller and the
 * registries may answer anything or revert.
 * Limits: up to 3 additional registries (`loop_iter` 3). Standard tokens, whose `balanceOf` always answers.
 */

methods {
    function CORE_POOL_COMPTROLLER() external returns (address) envfree;
    function poolRegistry() external returns (address) envfree;
    function maxLoopsLimit() external returns (uint256) envfree;
    function totalDistributions() external returns (uint256) envfree;
    function totalAdditionalPoolRegistries() external returns (uint256) envfree;
}

definition isSpread(IProtocolShareReserve.IncomeType incomeType) returns bool =
    incomeType == IProtocolShareReserve.IncomeType.SPREAD;

/// The registry answers, and lists the market
definition lists(address registry, address comptroller, address asset) returns bool =
    !registryFailsG[registry] && listedVTokenG[registry][comptroller][asset] != 0;

/// The registry answers, and does not list the market
definition misses(address registry, address comptroller, address asset) returns bool =
    !registryFailsG[registry] && listedVTokenG[registry][comptroller][asset] == 0;

/// An additional registry from position `i` on lists the market, and every one asked before it answers. `next` is the
/// same answer for the positions after `i`
function isFoundFrom(uint256 i, address comptroller, address asset, bool next) returns bool {
    if (i >= totalAdditionalPoolRegistries()) {
        return false;
    }
    address registry = currentContract.additionalPoolRegistries[i];
    return lists(registry, comptroller, asset) || (misses(registry, comptroller, asset) && next);
}

/// A registry lists the market, and every registry asked before it answers. Asked in the order of the code: the primary
/// one unless it is 0, then the additional ones
function marketIsFound(address comptroller, address asset) returns bool {
    address primary = poolRegistry();
    bool fromThird = isFoundFrom(2, comptroller, asset, false);
    bool fromSecond = isFoundFrom(1, comptroller, asset, fromThird);
    bool fromFirst = isFoundFrom(0, comptroller, asset, fromSecond);
    return (primary != 0 && lists(primary, comptroller, asset))
        || ((primary == 0 || misses(primary, comptroller, asset)) && fromFirst);
}

/// Whether position `i` of the list of targets holds exactly this entry. An empty position holds none
function targetIs(uint256 i, ProtocolShareReserve.Schema schema, uint16 percentage, address destination) returns bool {
    if (i >= totalDistributions()) {
        return false;
    }
    return currentContract.distributionTargets[i].schema == schema
        && currentContract.distributionTargets[i].percentage == percentage
        && currentContract.distributionTargets[i].destination == destination;
}

/// Whether position `i` of the additional registries holds this address. An empty position holds none
function registryIs(uint256 i, address registry) returns bool {
    if (i >= totalAdditionalPoolRegistries()) {
        return false;
    }
    return currentContract.additionalPoolRegistries[i] == registry;
}

/// Books exactly the balance above the total, under the calling pool and asset: SPREAD goes to PROTOCOL_RESERVES, every
/// other type to ADDITIONAL_REVENUE. Without such a surplus nothing is booked. No other amount changes
/// (ProtocolShareReserve.sol, `updateAssetsState` and `_getSchema`)
rule incomeIsBookedExactly(
    env e, address comptroller, address asset, IProtocolShareReserve.IncomeType incomeType,
    address anyComptroller, address anyAsset, ProtocolShareReserve.Schema anySchema
) {
    mathint balance = tokenBalanceG[asset][currentContract];
    mathint total = totalAssetReserve(asset);
    mathint surplus = balance > total ? balance - total : 0;
    mathint booked0 = assetsReserves(anyComptroller, anyAsset, anySchema);
    mathint total0 = totalAssetReserve(anyAsset);
    updateAssetsState(e, comptroller, asset, incomeType);
    bool isBookedHere = anyComptroller == comptroller && anyAsset == asset
        && (anySchema == ProtocolShareReserve.Schema.PROTOCOL_RESERVES <=> isSpread(incomeType));
    assert assetsReserves(anyComptroller, anyAsset, anySchema) == booked0 + (isBookedHere ? surplus : 0);
    assert totalAssetReserve(anyAsset) == total0 + (anyAsset == asset ? surplus : 0);
}

/// Income that is not a spread, on top of an amount booked before
rule incomeIsBookedExactlySatisfy(
    env e, address comptroller, address asset, IProtocolShareReserve.IncomeType incomeType
) {
    uint256 booked0 = assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.ADDITIONAL_REVENUE);
    updateAssetsState(e, comptroller, asset, incomeType);
    satisfy !isSpread(incomeType) && booked0 > 0
        && assetsReserves(comptroller, asset, ProtocolShareReserve.Schema.ADDITIONAL_REVENUE) > booked0;
}

/// Booking income moves no token, gives no allowance, and leaves targets, registries and the loop limit as they were
/// (ProtocolShareReserve.sol, `updateAssetsState`)
rule incomeChangesNothingElse(
    env e, address comptroller, address asset, IProtocolShareReserve.IncomeType incomeType,
    address token, address account, address spender,
    uint256 i, ProtocolShareReserve.Schema schema, uint16 percentage, address destination, address registry
) {
    uint256 balance0 = tokenBalanceG[token][account];
    uint256 allowance0 = tokenAllowanceG[token][account][spender];
    uint256 targets0 = totalDistributions();
    bool wasTarget = targetIs(i, schema, percentage, destination);
    address primary0 = poolRegistry();
    uint256 registries0 = totalAdditionalPoolRegistries();
    bool wasRegistry = registryIs(i, registry);
    uint256 limit0 = maxLoopsLimit();
    updateAssetsState(e, comptroller, asset, incomeType);
    assert tokenBalanceG[token][account] == balance0 && tokenAllowanceG[token][account][spender] == allowance0;
    assert totalDistributions() == targets0 && targetIs(i, schema, percentage, destination) == wasTarget;
    assert poolRegistry() == primary0 && totalAdditionalPoolRegistries() == registries0
        && registryIs(i, registry) == wasRegistry && maxLoopsLimit() == limit0;
}

/// Income is booked while targets and registries are set
rule incomeChangesNothingElseSatisfy(
    env e, address comptroller, address asset, IProtocolShareReserve.IncomeType incomeType
) {
    uint256 total0 = totalAssetReserve(asset);
    updateAssetsState(e, comptroller, asset, incomeType);
    satisfy totalAssetReserve(asset) > total0 && totalDistributions() > 0 && totalAdditionalPoolRegistries() > 0;
}

/// The call goes through exactly when the lock is open, no value is sent, the comptroller says it is one, the asset is
/// not 0, and the pool is the core pool or a registry lists the market. A token whose
/// `balanceOf` reverts would stop it too, which the model leaves out. The additions never overflow (ProtocolShareReserve.sol, `updateAssetsState` and `_isMarketRegistered`)
rule incomeRunsExactlyWhenMarketIsKnown(
    env e, address comptroller, address asset, IProtocolShareReserve.IncomeType incomeType
) {
    requireInvariant totalIsSumOfBooked(asset);
    requireInvariant balanceCoversBooked(asset);
    bool open = currentContract._status != 2;
    bool known = comptroller == CORE_POOL_COMPTROLLER() || marketIsFound(comptroller, asset);
    updateAssetsState@withrevert(e, comptroller, asset, incomeType);
    bool ran = !lastReverted;
    assert ran <=> open && e.msg.value == 0 && !comptrollerFailsG[comptroller] && isComptrollerG[comptroller]
        && asset != 0 && known;
}

/// The market is listed only in the third additional registry
rule incomeRunsExactlyWhenMarketIsKnownSatisfy(
    env e, address comptroller, address asset, IProtocolShareReserve.IncomeType incomeType
) {
    uint256 total0 = totalAssetReserve(asset);
    updateAssetsState(e, comptroller, asset, incomeType);
    satisfy totalAssetReserve(asset) > total0 && comptroller != CORE_POOL_COMPTROLLER() && poolRegistry() != 0
        && totalAdditionalPoolRegistries() == 3
        && misses(poolRegistry(), comptroller, asset)
        && misses(currentContract.additionalPoolRegistries[0], comptroller, asset)
        && misses(currentContract.additionalPoolRegistries[1], comptroller, asset)
        && lists(currentContract.additionalPoolRegistries[2], comptroller, asset);
}

/// The core pool books income although the registry does not answer
rule incomeRunsExactlyWhenMarketIsKnownCoreSatisfy(
    env e, address comptroller, address asset, IProtocolShareReserve.IncomeType incomeType
) {
    uint256 total0 = totalAssetReserve(asset);
    updateAssetsState(e, comptroller, asset, incomeType);
    satisfy totalAssetReserve(asset) > total0 && comptroller == CORE_POOL_COMPTROLLER() && poolRegistry() != 0
        && registryFailsG[poolRegistry()];
}
