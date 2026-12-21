import datetime as dt

from pydantic import BaseModel


class AgentRequestPublic(BaseModel):
    """What the consent page shows about an agent waiting for the user's answer."""

    client_name: str
    # host and port the code goes back to, e.g. localhost:33418, so the user sees where
    redirect_host: str
    expires_at: dt.datetime


class AgentRequestAnswer(BaseModel):
    """Where to send the browser after the user answered: back to the agent."""

    redirect_url: str
