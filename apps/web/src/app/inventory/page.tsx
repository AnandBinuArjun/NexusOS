"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ApiError, apiFetch } from "@/lib/api";

interface InventoryItem {
  id: string;
  sku: string;
  name: string;
  on_hand: string;
  reserved: string;
  version: number;
}

interface PurchaseOrder {
  id: string;
  po_number: string;
  supplier_name: string;
  status: string;
  total: string;
  currency: string;
}

export default function InventoryPage() {
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [pos, setPos] = useState<PurchaseOrder[]>([]);
  const [sku, setSku] = useState("");
  const [itemName, setItemName] = useState("");
  const [onHand, setOnHand] = useState("10");
  const [supplier, setSupplier] = useState("");
  const [poTotal, setPoTotal] = useState("500.00");
  const [currency, setCurrency] = useState("GBP");
  const [forbidden, setForbidden] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [inv, poList] = await Promise.all([
        apiFetch<InventoryItem[]>("/inventory"),
        apiFetch<PurchaseOrder[]>("/purchase-orders"),
      ]);
      setItems(inv);
      setPos(poList);
      setForbidden(false);
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        setForbidden(true);
      } else {
        setError(err instanceof Error ? err.message : "Failed to load inventory and purchase orders.");
      }
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAddItem = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/inventory", {
        method: "POST",
        body: JSON.stringify({ sku, name: itemName, on_hand: onHand }),
      });
      setSku("");
      setItemName("");
      setNotice("SKU created.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create SKU.");
    }
  };

  const handleReserve = async (itemId: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/inventory/${itemId}/reserve`, {
        method: "POST",
        body: JSON.stringify({ quantity: "1" }),
      });
      setNotice("Reserved 1 unit (negative stock blocked server-side).");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not reserve stock.");
    }
  };

  const handleCreatePo = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/purchase-orders", {
        method: "POST",
        body: JSON.stringify({ supplier_name: supplier, total: poTotal, currency }),
      });
      setSupplier("");
      setNotice("Draft purchase order created.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create purchase order.");
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Inventory &amp; Purchase Orders</h1>
          <p className="page-subtitle">Decimal-safe SKU stock reservations and draft supplier purchase orders.</p>
        </div>
      </div>

      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-success" role="status">{notice}</div>}

      {forbidden ? (
        <div className="banner banner-warning">
          <strong>403 Forbidden:</strong> Your role does not have <span className="mono">inventory:write</span> / <span className="mono">procurement:write</span> access.
        </div>
      ) : (
        <div style={{ display: "grid", gap: 20 }}>
          <div className="card">
            <h2 style={{ margin: "0 0 10px", fontSize: 15 }}>Add Inventory SKU</h2>
            <form onSubmit={handleAddItem} style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              <input className="input mono" required placeholder="SKU (e.g. LAP-PRO-14)" value={sku} onChange={(e) => setSku(e.target.value)} />
              <input className="input" required placeholder="Item name" value={itemName} onChange={(e) => setItemName(e.target.value)} />
              <input className="input" type="number" min="0" step="1" required value={onHand} onChange={(e) => setOnHand(e.target.value)} style={{ width: 110 }} />
              <button type="submit" className="btn btn-primary">Add SKU</button>
            </form>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>SKU</th>
                  <th>Name</th>
                  <th>On Hand</th>
                  <th>Reserved</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {items.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="empty-state">No inventory SKUs yet.</td>
                  </tr>
                ) : (
                  items.map((item) => (
                    <tr key={item.id}>
                      <td className="mono" style={{ fontWeight: 600 }}>{item.sku}</td>
                      <td>{item.name}</td>
                      <td className="mono">{item.on_hand}</td>
                      <td className="mono">{item.reserved}</td>
                      <td>
                        <button type="button" className="btn" onClick={() => handleReserve(item.id)}>Reserve 1</button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div className="card">
            <h2 style={{ margin: "0 0 10px", fontSize: 15 }}>Create Draft Purchase Order</h2>
            <form onSubmit={handleCreatePo} style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              <input className="input" required placeholder="Supplier name" value={supplier} onChange={(e) => setSupplier(e.target.value)} />
              <input className="input" type="number" min="0.01" step="0.01" required value={poTotal} onChange={(e) => setPoTotal(e.target.value)} style={{ width: 140 }} />
              <input className="input mono" maxLength={3} required value={currency} onChange={(e) => setCurrency(e.target.value.toUpperCase())} style={{ width: 80 }} />
              <button type="submit" className="btn btn-primary">Create PO</button>
            </form>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>PO Number</th>
                  <th>Supplier</th>
                  <th>Total</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {pos.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="empty-state">No purchase orders yet.</td>
                  </tr>
                ) : (
                  pos.map((po) => (
                    <tr key={po.id}>
                      <td className="mono" style={{ fontWeight: 600 }}>{po.po_number}</td>
                      <td>{po.supplier_name}</td>
                      <td className="mono">{po.currency} {po.total}</td>
                      <td><span className="badge badge-info">{po.status}</span></td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </AppShell>
  );
}
