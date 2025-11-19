import React, { useState } from "react";
import "./Budget.css";

function BudgetForm({ onSubmit, onCancel }) {
  const [budget, setBudget] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();
    const budgetValue = budget ? parseFloat(budget) : null;
    onSubmit(budgetValue);
  };

  return (
    <div className="budget-overlay">
      <div className="budget-form">
        <h3>What's your budget?</h3>
        <form onSubmit={handleSubmit}>
          <div className="budget-input-group">
            <span className="dollar-sign">$</span>
            <input
              type="number"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              placeholder="Enter max price"
              min="0"
              step="0.01"
              autoFocus
            />
          </div>
          <p className="budget-hint">Leave blank for no limit</p>
          <div className="budget-buttons">
            <button type="submit" className="budget-submit">
              Find Shoes
            </button>
            <button type="button" onClick={onCancel} className="budget-cancel">
              Cancel
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default BudgetForm;