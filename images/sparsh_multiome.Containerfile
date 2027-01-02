FROM localhost/leukemia_awgs/awgs_sv:1
USER 0:0
# sparsh_multiome: its packages stand in assets/software/sparsh_multiome.packages.tsv
COPY ["/home/hemat/anaconda3/envs/sparsh_multiome_v043", "/home/hemat/anaconda3/envs/sparsh_multiome_v043/"]
# sparsh_multiome_r: its packages stand in assets/software/sparsh_multiome_r.packages.tsv
COPY ["/goast/leukemia_awgs_refs/envs/multiome_classifiers_r", "/goast/leukemia_awgs_refs/envs/multiome_classifiers_r/"]
# modkit: one file
COPY ["/home/hemat/anaconda3/envs/sparsh_multiome/bin/modkit", "/home/hemat/anaconda3/envs/sparsh_multiome/bin/modkit"]
ENV CONDA_DEFAULT_ENV="sparsh_multiome_v043"
ENV CONDA_PREFIX="/home/hemat/anaconda3/envs/sparsh_multiome_v043"
ENV PATH="/home/hemat/anaconda3/envs/sparsh_multiome_v043/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
CMD ["/bin/bash"]
