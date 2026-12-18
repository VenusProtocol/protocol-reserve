import "TokenSummary.spec";

/*
 * What always holds for the booked amounts of ProtocolShareReserve. Checked in ReserveBooked.spec, and used by the
 * income and release specs through `requireInvariant`.
 */

methods {
    function totalAssetReserve(address) external returns (uint256) envfree;
    function assetsReserves(address, address, ProtocolShareReserve.Schema) external returns (uint256) envfree;
}

/// Mirror of `assetsReserves`, per comptroller, asset and schema
ghost mapping(address => mapping(address => mapping(ProtocolShareReserve.Schema => uint256))) bookedG {
    init_state axiom forall address a. (usum address c, ProtocolShareReserve.Schema s. bookedG[c][a][s]) == 0;
}

hook Sstore currentContract.assetsReserves[KEY address c][KEY address a][KEY ProtocolShareReserve.Schema s] uint256 v {
    bookedG[c][a][s] = v;
}

hook Sload uint256 v currentContract.assetsReserves[KEY address c][KEY address a][KEY ProtocolShareReserve.Schema s] {
    // The mirror follows every write
    require bookedG[c][a][s] == v;
}

/// The total of an asset is the sum of its booked amounts over all comptrollers and schemas
/// (ProtocolShareReserve.sol, `updateAssetsState` and `_releaseFund` write both)
invariant totalIsSumOfBooked(address asset)
    to_mathint(totalAssetReserve(asset)) == (usum address c, ProtocolShareReserve.Schema s. bookedG[c][asset][s]);

/// The reserve holds at least what it has booked (ProtocolShareReserve.sol, `updateAssetsState` and `_releaseFund`)
invariant balanceCoversBooked(address asset)
    tokenBalanceG[asset][currentContract] >= totalAssetReserve(asset);
