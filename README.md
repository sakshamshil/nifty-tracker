This is just a script for an investment strategy I wanted to test where what if we actually invest in markets when the market were down (instead of doing a traditional SIP). 
For assets choice I picked both top index ETFs from Indian and US Stock market ~ Nifty (NIFTYBEES) & S&P500 (VOOG). 
Strategy is pretty simple & straightforward, instead of spending 100% of money directly in SIP, I keep some money aside (~40-50%) and keep it in a seperate liquid fund. When the market corrects by 5% I deploy 50% of this cash pool, if the market corrects 10% I deploy rest of the 50% remaining cash pool. This is why I have chosen relatively safer index funds, so that even if the market continues to fall we can just hold it for longer and eventually make that alpha.

When the nifty_monitor script is ran, firstly it just sends a alert on my telegram using telegram bot with current prices and how far are we from our targets (also includes our current cash pool). In case the target is hit when the script is ran, it also sends an email, sms along with the telegram alert to make sure we don't miss our bid. I have just simply hosted it on Pythonanywhere and created a scheduled task to run it on 4pm everyday (market closure). 

Setup details in setup.md

I know this is straightforward but I just wanted to automate this process and test my findings. Eventually what I'd want to do is compare traditional SIPs vs buy on correction approaches to see which approach actually made more returns historically