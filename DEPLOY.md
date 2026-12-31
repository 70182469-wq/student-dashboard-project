# Put the dashboard on GitHub and AWS

## Part 1: run it on your laptop

1. Unzip the folder and open it in VS Code.
2. Open **Terminal > New Terminal** and run:

```bash
pip install -r requirements.txt
streamlit run app.py
```

If `streamlit` is not recognised, use `python -m streamlit run app.py`.
Stop it with Ctrl + C.

## Part 2: GitHub

1. On github.com press **+ > New repository**.
2. Name it `space-dashboard`, choose **Public**, do not add a README, press **Create repository**.
3. In the VS Code terminal run these lines. Put your own username in the `remote` line.

```bash
git init
git add .
git commit -m "Space dashboard"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/space-dashboard.git
git push -u origin main
```

If git asks who you are, run these two lines and commit again:

```bash
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

4. Refresh the GitHub page. `app.py` must be visible on the first page, not inside another folder.

## Part 3: AWS EC2

1. Open `aws_setup.sh` and change the `REPO=` line to your repository link, ending in `.git`.
2. Sign in to the AWS Console, search **EC2**, press **Launch instance**.
3. Fill in:
   - **Name:** space-dashboard
   - **Image:** Ubuntu, 64-bit (x86), marked *Free tier eligible*
   - **Instance type:** `t3.micro`, or `t3.small` if it is marked *Free tier eligible*
   - **Key pair:** Proceed without a key pair
   - **Network settings:** tick **Allow HTTP traffic from the internet**, untick SSH
   - **Storage:** 12 GiB
4. Open **Advanced details**, scroll to **User data** at the bottom, and paste all of `aws_setup.sh`.
5. Press **Launch instance** and wait 5 to 10 minutes.
6. Open **Instances**, click yours, copy the **Public IPv4 address** and open `http://THAT-ADDRESS`.
   Type `http`, not `https`.

### If the page does not open

- Wait the full 10 minutes first.
- Check that the address starts with `http://`.
- **Security** tab: there must be an inbound rule for port 80 from `0.0.0.0/0`.
- **Actions > Monitor and troubleshoot > Get system log** shows whether the server started.
- If the `REPO=` link was wrong, or the repository is private, terminate the instance and launch again.
  The script only runs on the first start.

### After marking

Select the instance and choose **Instance state > Terminate** so it stops using your credits.
Stopping and starting the instance gives it a new public address.
