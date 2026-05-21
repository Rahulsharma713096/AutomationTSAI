from http.server import HTTPServer, BaseHTTPRequestHandler


class SimpleHTTPRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        html = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Local Test Site</title>
        </head>
        <body>
            <h1>Welcome to the Local Site</h1>
            <p>This site is only on your local network.</p>
            <form id="login-form">
                <input type="text" id="username" name="username" placeholder="Username">
                <input type="password" id="password" name="password" placeholder="Password">
                <button type="submit" id="submit-btn">Login</button>
            </form>
            <a href="/dashboard">Go to Dashboard</a>
        </body>
        </html>
        """
        self.wfile.write(html.encode())


def run(server_class=HTTPServer, handler_class=SimpleHTTPRequestHandler):
    server_address = ('', 8000)
    httpd = server_class(server_address, handler_class)
    print("Starting local test server on http://localhost:8000")
    httpd.serve_forever()


if __name__ == "__main__":
    run()
