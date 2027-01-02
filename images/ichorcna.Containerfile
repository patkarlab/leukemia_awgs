FROM localhost/leukemia_awgs/base:1
USER 0:0
# ichorcna: its packages stand in assets/software/ichorcna.packages.tsv
COPY ["/home/hemat/anaconda3/envs/ichorCNA", "/home/hemat/anaconda3/envs/ichorCNA/"]
# runIchorCNA.R: one file
COPY ["/goast/hemat_data/programs/ichorCNA-0.4.0/scripts/runIchorCNA.R", "/goast/hemat_data/programs/ichorCNA-0.4.0/scripts/runIchorCNA.R"]
CMD ["/bin/bash"]
