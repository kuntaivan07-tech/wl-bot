"""Built-in network presets. Override any field in the UI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class NetworkPreset:
    name: str
    chain_id: int
    rpc_url: str
    explorer_tx: str  # format with {tx}
    native_symbol: str = "ETH"


NETWORKS: Dict[str, NetworkPreset] = {
    "Robinhood Chain": NetworkPreset(
        name="Robinhood Chain",
        chain_id=4663,
        rpc_url="https://rpc.mainnet.chain.robinhood.com",
        explorer_tx="https://8crv4vmq6tiu1yqr.blockscout.com/tx/{tx}",
        native_symbol="ETH",
    ),
    "Ethereum Mainnet": NetworkPreset(
        name="Ethereum",
        chain_id=1,
        rpc_url="https://ethereum.publicnode.com",
        explorer_tx="https://etherscan.io/tx/{tx}",
    ),
    "Base": NetworkPreset(
        name="Base",
        chain_id=8453,
        rpc_url="https://mainnet.base.org",
        explorer_tx="https://basescan.org/tx/{tx}",
    ),
    "Arbitrum One": NetworkPreset(
        name="Arbitrum One",
        chain_id=42161,
        rpc_url="https://arb1.arbitrum.io/rpc",
        explorer_tx="https://arbiscan.io/tx/{tx}",
    ),
    "Optimism": NetworkPreset(
        name="Optimism",
        chain_id=10,
        rpc_url="https://mainnet.optimism.io",
        explorer_tx="https://optimistic.etherscan.io/tx/{tx}",
    ),
    "Polygon": NetworkPreset(
        name="Polygon",
        chain_id=137,
        rpc_url="https://polygon-rpc.com",
        explorer_tx="https://polygonscan.com/tx/{tx}",
        native_symbol="MATIC",
    ),
    "Custom": NetworkPreset(
        name="Custom",
        chain_id=0,
        rpc_url="",
        explorer_tx="",
    ),
}

MINT_ABI_PRESETS: Dict[str, str] = {
    "mint()": '''[
  {"inputs": [], "name": "mint", "outputs": [], "stateMutability": "payable", "type": "function"}
]''',
    "mint(uint256 quantity)": '''[
  {"inputs": [{"internalType": "uint256", "name": "quantity", "type": "uint256"}],
   "name": "mint", "outputs": [], "stateMutability": "payable", "type": "function"}
]''',
    "publicMint(uint256 quantity)": '''[
  {"inputs": [{"internalType": "uint256", "name": "quantity", "type": "uint256"}],
   "name": "publicMint", "outputs": [], "stateMutability": "payable", "type": "function"}
]''',
    "safeMint(address to)": '''[
  {"inputs": [{"internalType": "address", "name": "to", "type": "address"}],
   "name": "safeMint", "outputs": [], "stateMutability": "nonpayable", "type": "function"}
]''',
    "mintTo(address to, uint256 quantity)": '''[
  {"inputs": [
      {"internalType": "address", "name": "to", "type": "address"},
      {"internalType": "uint256", "name": "quantity", "type": "uint256"}
   ],
   "name": "mintTo", "outputs": [], "stateMutability": "payable", "type": "function"}
]''',
    "claim()": '''[
  {"inputs": [], "name": "claim", "outputs": [], "stateMutability": "payable", "type": "function"}
]''',
}
