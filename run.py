# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

import os

from app import create_app
from app.core.config import env_bool, env_int

app = create_app()

if __name__ == "__main__":
    debug = env_bool("FLASK_DEBUG", env_bool("DEBUG", app.config.get("DEBUG", False)))
    host = os.environ.get("FLASK_RUN_HOST", os.environ.get("HOST", "127.0.0.1"))
    port = env_int("FLASK_RUN_PORT", env_int("PORT", 5000))
    app.run(debug=debug, host=host, port=port)
