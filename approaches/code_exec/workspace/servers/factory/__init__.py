"""factory-floor MCP server as a code API. One module per tool:

    list_datasets
    machine_oee
    downtime_pareto
    downtime_events
    scrap_summary
    get_work_orders
    late_work_orders
    inventory_alerts
    production_kpis
    search_records

Import only what you need, e.g. `from servers.factory.downtime_pareto import downtime_pareto`.
"""
