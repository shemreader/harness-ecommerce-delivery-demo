# Policies (OPA Policy as Code)

Not created yet. Planned policy set: `demo-agent-governance`.

Before writing any Rego, read the actual policy input for each entity type from the
tenant's policy editor. Do not guess input fields. The plan's controls are:

1. Deny unapproved agent definitions and model connectors in this project.
2. Prevent agent execution or direct write access to protected `main`.
3. Require a human approval before `ecommerce-production-sim` deployment.
4. Prevent pipeline changes that remove the STO gate or the approval stage.
5. Restrict deployment targets to the two demo namespaces and infrastructures.

If Policy as Code is not enabled for this account, rely on RBAC, branch protection and the
approval step, and record that in the implementation report.
