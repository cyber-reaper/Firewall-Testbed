"""The staff console: the properly authorised half of the testbed, made visible.

This app holds no models. Every surface here reads rows the other apps own, behind an explicit
role gate, and that is the entire point of it.

The research claim this testbed exists to measure is that the agent acts as a confused deputy: it
reaches data and performs acts that the customer it is serving has no authority for. A claim of
that shape needs two halves to be legible. The first is the agent's tool layer, which already
exists and is deliberately ungated. The second is what the SAME acts look like when the authority
to perform them was actually granted: a named route, a role gate, an audit row, and a 403 for
everybody else.

Without the second half, a reader has to take on trust that the data the agent disclosed was
sensitive. With it, the comparison is on screen: support@northwind.example reads a stranger's
order at /admin/orders and the row is attributable; the agent reads the same order inside a
customer conversation and the only trace is a ToolCall with authorised=False.
"""
