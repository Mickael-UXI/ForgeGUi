"""Forge Studio, the desktop app: a 3D stage and a conversation with one or two AI models.

A small web server on 127.0.0.1 serves the page and runs the agents. Every tool call of every agent
goes through :mod:`forge_studio.studio.toolbox`, which is where permission is asked for.
"""
