# API that Terraform needs to manage billing budgets.
resource "google_project_service" "billing_budgets" {
  service            = "billingbudgets.googleapis.com"
  disable_on_destroy = false
}

# Emails at $1, $5 and $20 a month. It only warns and doesn't stop any spending.
resource "google_billing_budget" "monthly_alert" {
  billing_account = var.billing_account_id
  display_name    = "pipeline-factory-budget-alert-20"

  budget_filter {
    calendar_period        = "MONTH"
    credit_types_treatment = "INCLUDE_ALL_CREDITS"
  }

  amount {
    specified_amount {
      currency_code = "USD"
      units         = "20"
    }
  }

  threshold_rules {
    threshold_percent = 0.05
  }
  threshold_rules {
    threshold_percent = 0.25
  }
  threshold_rules {
    threshold_percent = 1.0
  }

  depends_on = [google_project_service.billing_budgets]
}

# The four $5 spend caps (Cloud Run, Cloud Run functions, Gemini API, Vertex AI) are managed in the
# console, because the Terraform provider can't set spend caps yet.
