from flask import Flask,request,redirect,url_for,render_template,session
import mysql.connector

from werkzeug.utils import secure_filename  #To makes the uploaded filename safe.

import os
import uuid  #To generates random unique ID
import random
import string
import datetime

from flask_mail import Mail, Message 

import razorpay
from dotenv import load_dotenv
from flask import g, abort
from werkzeug.security import generate_password_hash, check_password_hash
load_dotenv()
ecom = Flask(__name__)
ecom.secret_key = os.getenv("SECRET_KEY") or os.urandom(32)
ecom.config.update(MAX_CONTENT_LENGTH=10*1024*1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
razorpay_key = os.getenv("RAZORPAY_KEY_ID")
razorpay_secret = os.getenv("RAZORPAY_KEY_SECRET")
razorpay_client = razorpay.Client(auth=(razorpay_key, razorpay_secret)) if razorpay_key and razorpay_secret else None
admin_data = {"username": os.getenv("ADMIN_USERNAME", "eshwar"), "profile_name": "eshwar2003"}
admin_password = os.getenv("ADMIN_PASSWORD")

class Database:
    def connection(self):
        if "db" not in g:
            g.db = mysql.connector.connect(host=os.getenv("DB_HOST", "localhost"), user=os.getenv("DB_USER", "root"), password=os.getenv("DB_PASSWORD", ""), database=os.getenv("DB_NAME", "ecom"))
        return g.db
    def cursor(self, **kwargs):
        return self.connection().cursor(buffered=True, **kwargs)
    def commit(self):
        self.connection().commit()
    def rollback(self):
        self.connection().rollback()
connect_db = Database()
class CursorProxy:
    def execute(self, query, params=()):
        if "cursor" not in g:
            g.cursor = connect_db.cursor()
        return g.cursor.execute(query, params)
    def fetchone(self): return g.cursor.fetchone()
    def fetchall(self): return g.cursor.fetchall()
cursr_pnt = CursorProxy()
@ecom.teardown_appcontext
def close_db(error):
    db = g.pop("db", None)
    if db is not None: db.close()

ecom.config['MAIL_SERVER'] = 'smtp.gmail.com' 
ecom.config['MAIL_PORT'] = 587 
ecom.config['MAIL_USE_TLS'] = True 
ecom.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
ecom.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')
ecom.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_DEFAULT_SENDER')
 
mail = Mail(ecom) 



# Generate product_id
def generate_product_id():
    date_part = datetime.datetime.now().strftime("%Y%m%d")
    random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"PRD_{date_part}_{random_part}"

# Function to generate a random Order ID 
def generate_order_id(): 
    date_part = datetime.datetime.now().strftime("%Y%m%d%H%M") 
    random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4)) 
    return f"ORD_{date_part}_{random_part}" 

# for sending mail to user when this function is called
def send_order_email(user_email, order_id): 
    if not ecom.config.get("MAIL_USERNAME") or not ecom.config.get("MAIL_PASSWORD"):
        return
    try: 
        msg = Message(f"Order Confirmed: {order_id}", 
                      recipients=[user_email]) 
        msg.body = f"""Hello, 
 
Your order has been placed successfully! 
Order ID: {order_id} 
 
Thank you for shopping with us!""" 
        mail.send(msg) 
    except Exception as e: 
        print(f"Mail failed: {e}") 

#getting a single image path from the productid folder in static
def get_product_image(product_id):
    folder_path = os.path.join('static', 'images', product_id)

    if os.path.exists(folder_path):
        files = os.listdir(folder_path)
        if files:
            return f"images/{product_id}/{files[0]}"  # first image

    return "images/default.png"  # fallback image


@ecom.route("/")   
def welcome():     

    return render_template("welcome.html")    

@ecom.route("/admin",methods=["GET","POST"])
def admin():
 return render_template("admin_form.html")


@ecom.route("/user",methods=["GET","POST"])
def user():
 return render_template("user_form.html")

@ecom.route("/admin_login",methods=["GET","POST"])
def admin_login():
   if "profile_name" in session:
      return redirect(url_for("user_dashboard"))

   elif "name" in session:  #If already logged in, redirect to dashboard
        return redirect(url_for("admin_dashboard"))
   if request.method=="POST":
      admin_name=request.form["admin_name"]
      a_password=request.form["admin_password"]
      if admin_data["username"]==admin_name:
          if admin_password and a_password == admin_password:
             session["name"]=admin_data["profile_name"] #storing of profile name
             return  redirect(url_for("admin_dashboard"))
          else:
             return render_template("admin_form.html",note="password incorrect")
      else:
         return render_template("admin_form.html",note="username incorrect")
      
   return render_template("admin_form.html")

#admin dashboard   
@ecom.route("/admin_dashboard",methods=["GET","POST"])
def admin_dashboard():
   
   if "profile_name" in session:

      return redirect(url_for("user_dashboard"))
   
   elif "name" not in session:
     return redirect(url_for("admin_login"))
    # Fetch products
   cursr_pnt.execute("SELECT product_id, product, category, price FROM products;")
   db_products = cursr_pnt.fetchall()
   # 🔥 Attach images
   products = []
   for p in db_products:
        products.append({
            "id": p[0],
            "name": p[1],
            "category": p[2],
            "price": p[3],
            "image": get_product_image(p[0])
        })



   
   return render_template("admin_dashboard.html",name=session.get("name"),products=products)

@ecom.route("/user_login",methods=["GET","POST"])
def user_login():
   if "name" in session:
      return redirect(url_for("admin_dashboard"))

   elif "profile_name" in session:  #If already logged in, redirect to dashboard
        return redirect(url_for("user_dashboard"))
   
   
   if request.method=="POST":
      user_name=request.form["user_name"]
      user_password=request.form["user_password"]
      cursr_pnt.execute("select user from user_data where user=%s",(user_name,))
      if cursr_pnt.fetchall():
           cursr_pnt.execute("select user,pin,profile_name,email from user_data where user=%s",(user_name,))
           db_data=cursr_pnt.fetchall()#[["s","s1234","bsk","bsk@gtmail"]]
           pin=str(db_data[0][1])

           if check_password_hash(pin, user_password):
             session["profile_name"]=str(db_data[0][2])
             session["email"]=str(db_data[0][3])
             return  redirect(url_for("user_dashboard")) 
           else:
              
              return render_template("user_form.html",msg="password is incorrect")


      else:
         
         return render_template("user_form.html",msg="user not registered plz sign-in  ")
    
   return render_template("user_form.html")

#user dashboard
@ecom.route("/user_dashboard",methods=["GET","POST"])
def user_dashboard():

   if "name" in session:
      return redirect(url_for("admin_dashboard"))
   elif "profile_name" not in session:
     return redirect(url_for("user_login"))
   
   search = request.args.get("search", "")
   category = request.args.get("category", "")
   query = "SELECT product_id, product, category, price FROM products WHERE 1=1"
   params = []
   if search:
       query += " AND product LIKE %s"
       params.append(f"%{search}%")
   if category:
       query += " AND category=%s"
       params.append(category)
   cursr_pnt.execute(query, tuple(params))
   products = [{"id": p[0], "name": p[1], "category": p[2], "price": p[3], "image": get_product_image(p[0])} for p in cursr_pnt.fetchall()]
   return render_template("user_dashboard.html", name=session.get("profile_name"), products=products)


@ecom.route("/logout",methods=["GET","POST"])
def logout():
   session.clear()
   return render_template("welcome.html")

@ecom.route("/user_register_form", methods=["GET", "POST"])
def user_register_form():
   return redirect(url_for("user_register"))

@ecom.route("/user_register", methods=["GET", "POST"])
def user_register():
      if "name" in session:
        return redirect(url_for("admin_dashboard"))
      elif "profile_name"  in session:
         return redirect(url_for("user_dashboard"))
      
      if request.method=="POST":
          user=request.form["u_n"]
          pin=request.form["pn"]
          profile_name=request.form["pf_n"]
          email=request.form["eml"]
          cursr_pnt.execute("select user from user_data where user=%s;",(user,))
          if cursr_pnt.fetchall():
             return render_template("user_register.html",msg="*username already exists plz try with other")
          else:
             cursr_pnt.execute("select email from user_data where email=%s;",(email,))
             if cursr_pnt.fetchall():
                return render_template("user_register.html",msg="*email already exists plz try with other")
             else:
                cursr_pnt.execute("insert into user_data(user,pin,profile_name,email) values(%s,%s,%s,%s);",(user,generate_password_hash(pin),profile_name,email))
                connect_db.commit()
                return render_template("user_form.html",msg1="*user registered sucessfully plz login now ")
      return render_template("user_register.html")


   
@ecom.route("/add_details",methods=["GET","POST"])
def add_details():
     if 'name' not in session:
        return redirect(url_for('admin_login'))
     else:
        
      return redirect(url_for("add_details_form"))

     

@ecom.route("/add_details_form",methods=["GET","POST"])
def add_details_form():
      if 'name' not in session:
        return redirect(url_for('admin_login'))
      if request.method == 'POST':

        # 🔹 Form data
        name = request.form['name']
        price = request.form['price']
        category = request.form['category']
        quantity=request.form["quantity"]
        details = request.form['details']

        # 🔥 Generate product_id
        product_id = generate_product_id()

        # 🔹 Insert into MySQL
        query = """
        INSERT INTO products (product_id, product, category, quantity , price, product_details)
        VALUES (%s, %s, %s, %s, %s,%s)
        """
        cursr_pnt.execute(query, (product_id, name, category,quantity ,price, details))
        connect_db.commit()

        # 🔹 Create folder inside static/images
        folder_name = product_id   #  only product_id
        folder_path = os.path.join('static', 'images', folder_name)

        os.makedirs(folder_path, exist_ok=True)

        

        # 🔹 Save images
        images = request.files.getlist('images[]')

        for image in images:
            if image and image.filename and image.filename.rsplit(".", 1)[-1].lower() in {"jpg", "jpeg", "png", "webp", "gif"}:
                filename = secure_filename(image.filename)

                
                unique_name = str(uuid.uuid4()) + "_" + filename

                image.save(os.path.join(folder_path, unique_name))

        return redirect(url_for('admin_dashboard'))
        
      return render_template("add_product_details.html")



@ecom.route('/product/<product_id>')
def product_page(product_id):
    cursor = connect_db.cursor(dictionary=True)

    # Get product
    cursor.execute("SELECT * FROM products WHERE product_id=%s;", (product_id,))
    product = cursor.fetchone()

    if not product:
        return "Product not found", 404

    #Image folder path
    image_folder = os.path.join('static', 'images', product_id)

    images = []
    if os.path.exists(image_folder):
        for file in os.listdir(image_folder):
            
           images.append(f"images/{product_id}/{file}")

    images.sort()  # sorting of images

    return render_template("product_page.html", product=product, images=images)

@ecom.route("/add_to_cart", methods=["POST"])
def add_to_cart():
    if "profile_name" not in session:
        return redirect(url_for("user_login"))

    product_id = request.form.get("product_id")
# 
    # Initialize cart if not exists
    if "cart" not in session:
        session["cart"] = {}

    cart = session["cart"]

    # If product already in cart → increase quantity
    if product_id in cart:
        cart[product_id] += 1
    else:
        cart[product_id] = 1

    session["cart"] = cart  # save back to session

    return redirect(url_for("view_cart"))

@ecom.route("/cart")
def view_cart():
    if "profile_name" not in session:
        return redirect(url_for("user_login"))

    cart = session.get("cart", {})

    cart_items = []
    total_price = 0

    for product_id, qty in cart.items():
        cursr_pnt.execute(
            "SELECT product_id, product, price FROM products WHERE product_id=%s",
            (product_id,)
        )
        product = cursr_pnt.fetchone()

        if product:
            item_total = product[2] * qty
            total_price += item_total

            cart_items.append({
                "id": product[0],
                "name": product[1],
                "price": product[2],
                "quantity": qty,
                "total": item_total,
                "image": get_product_image(product[0])
            })

    return render_template("cart.html", cart_items=cart_items, total_price=total_price)


@ecom.route("/remove_from_cart/<product_id>")
def remove_from_cart(product_id):
    cart = session.get("cart", {})

    if product_id in cart:
        cart.pop(product_id)

    session["cart"] = cart

    return redirect(url_for("view_cart"))

@ecom.route("/empty_cart")
def empty_cart():
    if "profile_name" not in session:
        return redirect(url_for("user_login"))

    cart = session.get("cart", {})

    if cart:
        cart.clear()
        session["cart"] = cart

    return redirect(url_for("view_cart"))

@ecom.route("/update_product/<product_id>", methods=["GET", "POST"]) 
def update_product_form(product_id): 
 
    if 'name' not in session: 
        return redirect(url_for('admin_login')) 
 
    # Fetch product details 
    cursor = connect_db.cursor(dictionary=True) 
    cursor.execute("SELECT * FROM products WHERE product_id=%s", (product_id,)) 
    product = cursor.fetchone() 
 
    # Get existing images 
    image_folder = os.path.join('static', 'images', product_id) 
    images = [] 
 
    if os.path.exists(image_folder): 
        for file in os.listdir(image_folder): 
            
            images.append(file) 
 
    if request.method == "POST": 
 
        # 🔹 Update price 
        new_price = request.form.get("price") 
 
        cursr_pnt.execute( 
            "UPDATE products SET price=%s WHERE product_id=%s", 
            (new_price, product_id) 
        ) 
        connect_db.commit() 
 
        # 🔥 DELETE selected images 
        delete_images = request.form.getlist("delete_images") 
 
        for img in delete_images: 
            img_path = os.path.join(image_folder, os.path.basename(img)) 
            if os.path.exists(img_path): 
                os.remove(img_path) 
 
        # 🔥 ADD new images 
        os.makedirs(image_folder, exist_ok=True)
        new_images = request.files.getlist("new_images") 
 
        for image in new_images: 
            if image and image.filename and image.filename.rsplit(".", 1)[-1].lower() in {"jpg", "jpeg", "png", "webp", "gif"}: 
                filename = secure_filename(image.filename) 
                unique_name = str(uuid.uuid4()) + "_" + filename 
                image.save(os.path.join(image_folder, unique_name)) 
 
        return redirect(url_for("admin_dashboard")) 
 
    return render_template("update_product.html", product=product, images=images) 


#delete a product
@ecom.route("/delete_product/<product_id>", methods=["POST"])
def delete_product(product_id):

    if "name" not in session:
        return redirect(url_for("admin_login"))

    # 🔹 Delete from DB
    cursr_pnt.execute("DELETE FROM products WHERE product_id=%s", (product_id,))
    connect_db.commit()

    # 🔹 Delete images folder
    folder_path = os.path.join('static', 'images', product_id)

    if os.path.exists(folder_path):
        for file in os.listdir(folder_path):
            os.remove(os.path.join(folder_path, file))
        os.rmdir(folder_path)

    return redirect(url_for("admin_dashboard"))

 
 
@ecom.route("/address", methods=["GET", "POST"])
def address():
    if "profile_name" not in session:
        return redirect(url_for("user_login"))

    if request.method == "POST":
        session["address"] = {
            "name": request.form.get("name"),
            "phone": request.form.get("phone"),
            "address": request.form.get("address"),
            "city": request.form.get("city"),
            "pincode": request.form.get("pincode")
        }

        product_id = request.form.get("product_id")

        if product_id:
            return redirect(url_for("checkout", product_id=product_id))
        else:
            return redirect(url_for("checkout"))

    return render_template("address.html", product_id=request.args.get("product_id"))




@ecom.route("/checkout", methods=["GET", "POST"])
def checkout():

    if "profile_name" not in session:
        return redirect(url_for("user_login"))

    if "address" not in session:
        return redirect(url_for("address"))

    cart = session.get("cart", {})
    buy_now_id = request.form.get("product_id") or request.args.get("product_id")

    # Decide items
    if buy_now_id:
        items_to_purchase = {buy_now_id: 1}
    else:
        items_to_purchase = cart

    if not items_to_purchase:
        return redirect(url_for("user_dashboard"))

    total_amount = 0

    for p_id, qty in items_to_purchase.items():
        cursr_pnt.execute("SELECT price FROM products WHERE product_id=%s", (p_id,))
        result = cursr_pnt.fetchone()
        
        if not result:
            continue

        price = result[0]
        total_amount += price * qty

    # Convert to paise
    amount_in_paise = int(total_amount * 100)

    if not razorpay_client:
        return "Configure Razorpay test credentials to enable checkout.", 503
    # Create Razorpay Order
    razorpay_order = razorpay_client.order.create({
        "amount": amount_in_paise,
        "currency": "INR",
        "payment_capture": 1
    })

    # Store in session
    session["items_to_purchase"] = items_to_purchase
    session["razorpay_order_id"] = razorpay_order["id"]

    return render_template(
        "payment.html",
        order_id=razorpay_order["id"],
        amount=amount_in_paise,
        key_id=razorpay_key,
        user_email=session.get("email"),
        name=session.get("profile_name")
    )



@ecom.route("/payment_success", methods=["POST"])
def payment_success():

    if "profile_name" not in session:
        return redirect(url_for("user_login"))

    # 🔥 Get Razorpay response from hidden inputs
    razorpay_order_id = request.form.get("razorpay_order_id")
    razorpay_payment_id = request.form.get("razorpay_payment_id")
    razorpay_signature = request.form.get("razorpay_signature")

    if not razorpay_client or not razorpay_order_id or razorpay_order_id != session.get("razorpay_order_id"):
        abort(400)
    try:
        # ✅ Verify payment signature
        razorpay_client.utility.verify_payment_signature({
            'razorpay_order_id': razorpay_order_id,
            'razorpay_payment_id': razorpay_payment_id,
            'razorpay_signature': razorpay_signature
        })

        # ✅ If verified → process order
        items = session.get("items_to_purchase", {})
        address = session.get("address")
        user_email = session.get("email")
        profile_name = session.get("profile_name")

        final_order_id = None  # to show in success page

        for p_id, qty in items.items():

            # 🔹 Generate custom order ID
            order_id = generate_order_id()
            final_order_id = order_id

            # 🔹 Get product details
            cursr_pnt.execute(
                "SELECT product, price FROM products WHERE product_id=%s",
                (p_id,)
            )
            result = cursr_pnt.fetchone()

            if not result:
                continue

            product_name, price = result

            # 🔥 Insert into orders table
            cursr_pnt.execute("""
            INSERT INTO orders 
            (order_id, profile_name, product_id, price, user_email, product_name, quantity, address, payment_id)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
            order_id,
                  profile_name,
                         p_id,
                          price,
                       user_email,
                          product_name,
                             qty,
                      str(address),
                             razorpay_payment_id
                              ))
        connect_db.commit()

        # ✅ Send confirmation mail
        if user_email and final_order_id:
            send_order_email(user_email, final_order_id)

        # ✅ Clear session
        session.pop("razorpay_order_id", None)
        session.pop("cart", None)
        session.pop("items_to_purchase", None)
        session.pop("address", None)

        # ✅ Redirect to success page
        return render_template("order_success.html", order_no=final_order_id)

    except Exception as e:
        print("Verification Error:", e)
        connect_db.rollback()
        return "Payment could not be confirmed. Contact support before retrying.", 400


@ecom.route("/payment_failed/<data>")
def payment_failed(data):
   
   return f"payment failed {data} "



if __name__=="__main__":
    ecom.run(debug=False)


