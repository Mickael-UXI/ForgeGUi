"""The remote gateway: MCP over HTTP and a REST door, for clients that need a URL.

Everything that arrives here is untrusted. ``guard`` decides who may come in, ``audit`` writes down
what they did, and the tools are the same ones every other front door runs.
"""
