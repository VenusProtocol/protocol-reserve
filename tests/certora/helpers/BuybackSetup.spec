/*
 * Getters and definitions shared by the Buyback specs.
 */

methods {
    function DESTINATION() external returns (address) envfree;
    function BASE_ASSET() external returns (address) envfree;
    function PROTOCOL_SHARE_RESERVE() external returns (address) envfree;
    function RESILIENT_ORACLE() external returns (address) envfree;
    function allowedRouters(address) external returns (bool) envfree;
    function assetsReserves(address) external returns (uint256) envfree;
    function dailyCapUsd() external returns (uint256) envfree;
    function slippageEventUsd() external returns (uint256) envfree;
    function usdConsumedInWindow() external returns (uint256) envfree;
    function lastUpdate() external returns (uint256) envfree;
}

/// TokenBuyback.sol, `WINDOW`
definition WINDOW() returns mathint = 86400;

definition isExecute(method f) returns bool =
    f.selector == sig:executeBuyback(address,uint256,uint256,uint256,address,bytes,address).selector;
definition isForward(method f) returns bool = f.selector == sig:forwardBaseAsset(address,uint256).selector;
definition isSweep(method f) returns bool = f.selector == sig:sweepToken(address,address,uint256).selector;
definition isUpdateAssets(method f) returns bool = f.selector == sig:updateAssetsState(address,address).selector;
definition isSetCap(method f) returns bool = f.selector == sig:setDailyCapUsd(uint256).selector;
definition isSetThreshold(method f) returns bool = f.selector == sig:setSlippageEventUsd(uint256).selector;
definition isSetRouter(method f) returns bool = f.selector == sig:setAllowedRouter(address,bool).selector;
definition isInitialize(method f) returns bool = f.selector == sig:initialize(address,uint256,uint256).selector;

/// The functions with the reentrancy lock
definition hasLock(method f) returns bool = isExecute(f) || isForward(f) || isSweep(f) || isUpdateAssets(f);

/// Only in the harness, so not part of the deployed contract
definition harnessOnly(method f) returns bool =
    f.selector == sig:enforceCapAndDetectSlippage(address,uint256,uint256).selector;

/// The functions of the deployed contract that can change something
definition canWrite(method f) returns bool = !f.isView && !f.isPure && !harnessOnly(f);
