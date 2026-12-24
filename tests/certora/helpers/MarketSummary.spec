/*
 * Comptrollers and pool registries, as ProtocolShareReserve asks them.
 *
 * Any address may answer anything, or revert (no code, or not a comptroller or registry). Each answer is fixed during a
 * rule. Both are view functions, so they change nothing.
 */

methods {
    function _.isComptroller() external => comptrollerAnswer(calledContract) expect bool;
    function _.getVTokenForAsset(address comptroller, address asset) external
        => registryAnswer(calledContract, comptroller, asset) expect address;
}

persistent ghost mapping(address => bool) isComptrollerG;
persistent ghost mapping(address => bool) comptrollerFailsG;
/// Per registry, comptroller and asset
persistent ghost mapping(address => mapping(address => mapping(address => address))) listedVTokenG;
persistent ghost mapping(address => bool) registryFailsG;

function comptrollerAnswer(address comptroller) returns bool {
    if (comptrollerFailsG[comptroller]) {
        revert();
    }
    return isComptrollerG[comptroller];
}

function registryAnswer(address registry, address comptroller, address asset) returns address {
    if (registryFailsG[registry]) {
        revert();
    }
    return listedVTokenG[registry][comptroller][asset];
}
