from inkasakti_theme import __version__

app_name = "inkasakti_theme"
app_title = "Inkasakti Theme"
app_publisher = "PT Inkasakti"
app_description = "Inkasakti design system for ERPNext v16: desk, login and HR app"
app_email = "it@inkasakti.co.id"
app_license = "mit"
required_apps = ["erpnext"]

# cache key: raise __version__ in __init__.py after changing any file in public/
V = __version__
A = "/assets/inkasakti_theme"

app_include_css = [f"{A}/css/{name}.css?v={V}" for name in ("tokens", "frappe-map", "desk/base", "desk/sidebar", "desk/controls", "desk/list-form", "desk/home", "desk/modules")]
app_include_js = [f"{A}/js/{name}.js?v={V}" for name in ("config", "icons", "home", "modules")]  # order matters: data, icons, then drawing
web_include_css = [f"{A}/css/tokens.css?v={V}", f"{A}/css/web/login.css?v={V}"]

app_logo_url = f"{A}/brand/mark.svg"  # square spots (navbar, splash); login swaps in the horizontal logo
website_context = {"favicon": f"{A}/brand/mark.svg", "splash_image": f"{A}/brand/logo.png"}

after_request = ["inkasakti_theme.inject.after_request"]
