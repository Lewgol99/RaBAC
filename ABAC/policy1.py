from py_abac import PDP, Policy, AccessRequest
from py_abac.storage.memory import MemoryStorage

policy_json = {
    "uid": "doc-read-same-dept",
    "description": "Managers can read documents owned by their own department, from the office network.",
    "effect": "allow",
    "targets": {"action_id": "*"},         
    "rules": {
        "subject": {                         
            "$.role": {"condition": "Equals", "value": "manager"},
            "$.department": {"condition": "EqualsAttribute",
                             "ace": "resource", "path": "$.department"}
        },
        "resource": {
            "$.type": {"condition": "Equals", "value": "document"}
        },
        "action": {
            "$.method": {"condition": "Equals", "value": "read"}
        },
        "context": {
            "$.ip": {"condition": "CIDR", "value": "10.0.0.0/8"}
        }
    },
    "priority": 0
}
