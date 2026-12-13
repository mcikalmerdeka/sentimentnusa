from sentimentnusa import session
from sentimentnusa.views.analyze import render

session.init_session_state()
render()
